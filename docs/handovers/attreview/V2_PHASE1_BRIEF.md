# ATTREVIEW-V2 Phase 1 — rebuild the portal Attendance review board

Worktree: `/Users/adity/Documents/GitHub/gitlocal-attreview2` (branch `attreview-v2`, from `origin/19.1`).
Work only here. **Do not commit, push, deploy, ssh to any server, or start other agents.**
Module in scope: `pb_me_attendance_review` only (plus read-only reading of `pb_attendance_policy`, `pb_me_team`).

## 1. Goal

The owner reviewed a clickable mock-up and approved it:
`docs/handovers/attreview/attendance-review-v2-poc.html` (open it in a browser; read its "What is new on
this screen?" panel). Build Phase 1 of it into the real screen at `/my/team/attendance`.

Phase 1 = everything in the mock-up **except**: "On leave", "Day off", "Absent" (the "What happened on
this day?" choice cards), leave types, the attendance-allowance dots/rule, and the per-person month strip.
Those are Phase 2 or dropped. Do not build them, and do not leave dead controls for them.

The mock-up is the visual and wording reference (layout, spacing, colours, pills, counters, date box,
calendar grid, row tag, rules box, toast, batch bar). The real screen keeps its existing shared look
(Inter, the tokens at the top of `review.css`, existing icons via `ico()`), so reuse existing tokens/classes
where they exist and port the mock-up's CSS for the new parts.

## 2. Verified facts (do not work these out again)

`rv` = `review.py`, `sh` = `sheet.py`, `js` = `static/src/review.js` (line numbers as of branch start).

Data flow
- Client `api(op, params)` js:949 POSTs to `/my/team/attendance/data` (`portal.py:20`; payload cap 24,000 chars
  except `confirm_days`, 2.6 MB overall). Dispatcher `sh:194` handles `timesheets`, `confirm_days`, else `rv:343`.
- `list` (js:977 `loadDays`, server `rv:91`) → `{admin, departments, company, user, days[], tz, today}`; not
  date-bounded; client filters by `from`/`to`.
- `timesheets {from,to}` (js:1623 `loadSheet`, server `sh:200`, range < 62 days) → `{rows}`.
  Row (`sh:182`): `id` (roster `hr.shift.planning` id), `person`, `version` (signature hash), `state`
  (`ready|check|wait|yes`), `k` (kind incl. absent, missing, shift, night, ot, draft, locked, overlap, unclear),
  `night`, `suggest`, `shift`, `taps`, `first`, `last` (HH:MM), `next`, `normal`, `ot`, `breaks` (minutes or null),
  `approved`, `by`, `name`, `code`, `dep`.
- `confirm_days {items:[{id,version}]}` (js:1814 inside `askDays`, server `sh:207-223`) requires state `ready` and
  matching signature; writes `pb.team.day.confirmation` (unique roster id + signature). **No un-confirm op exists.**
- `detail {id}` (js:1158) → `_facts` (`rv:162`). `preview {...}` (js:1397, server around `rv:313`) →
  `{normal, breaks, overtime, worked, deduction, night, warning, pieces, correction}` minutes; it drops `late_minutes`.
- `save`, `ask`, `return`, `reopen`, `publish`, `approve`, `batch` go through `commitDay` (js:1466).
- Review records and timesheet rows share the roster id. `byId` holds only flagged days (ready/confirmed days
  have no review record).
- Today "Review >" on a timesheet row calls `seeDay(id)` (js:1752, 1830) = a summary dialog; only from there
  "Open review" calls `openIssue(key, hasSuggestion)` (js:1905), which switches tab and renders the full workspace.

Why the board is slow
- `_team_sheet` (`sh:63`) calls `self._list(False, team)` (`sh:83`) which scans the whole review history and every
  flagged roster row regardless of the requested range; `_pb_excused_dates()` runs there and again at `sh:91`.
- `confirm_days` runs `_team_sheet` again.
- Client reloads the sheet on every `render()` while on the Timesheets tab (`sheetTab()` js:1567/1586), including the
  language toggle.
- Default period (js:1000-1004) = month of the first To-review record → a whole month (≈13,500 rows on one tenant).

Rules data
- Lateness bands: model `pb.attendance.policy.band` (`pb_attendance_policy/models/policy.py:135-145`: `category`
  worker|manager, `minimum` inclusive, `maximum` exclusive, `open_ended`, `hours` = additional hours deducted,
  `pay_late_minutes`). Applied in `pb_attendance_policy/engine.py:10-27` (`late = first - start`, one band by
  category + minutes; returns `late_minutes`, `penalty_hours`, `requested_penalty_hours`). Built inline at
  `policy.py:369-370`; category = `row.pb_category or employee.pb_attendance_category`.
- `pb_calculation_json` (`policy.py:443`) holds `late_minutes`, `penalty_hours`, `requested_penalty_hours`, `first`,
  `last`, `segments`. `sh:119` already parses it per row (for `break_hours`, `work_rules_id`).
- Shift rules: `pb.attendance.policy.shift` (`policy.py:159-168`: normal window, unpaid break start/hours, second break).

Client structure
- One file, global functions called from inline `onclick` strings, top-level `let` state (js:49-63, 325, 938, 1376,
  1489, 1561, 1597, 1904). `render()` js:173 → header/tabs → `sheetTab()` js:1567 → `loadSheet`/`drawSheet` js:1703,
  or `drawList()` js:208 + `drawDetail()` js:1130 → `displayDay` js:1205 → `previewDay`.
- `pick(i)` js:258; `dialog()` js:287; calendar `dates()` js:658, `drawCal` js:866, `applyCal` js:905, `setDates` js:915;
  `t(en, vi)` js:64; language toggle inline `vi=!vi;render()` js:177; role flag `hr()` js:131 (server `admin`).
- Role-dependent UI: Reopen js:1283, Return js:1291, Ask js:1293 (team managers), Publish js:1296, Approve js:1302,
  batch `canBatch` js:1490, save-button text js:1409. Keep every one working.
- `previewDay` finds the approve button with `querySelector('.actions button[onclick*="approve"]')`.
- Stale guards `daySequence`, `previewSequence`, `sheetSeq`; `busy`/`body.busy` gate commits. No storage/URL use.
- `#modal` toggles `.calendar` and `.timeSheet`; `dialog()` strips both. Closing a dialog leaves its DOM in `#modal`
  (this caused the bug fixed in 19.0.1.1.1 — always scope DOM queries to their container).
- `portal.xml` pins `review.js?v=3` and `review.css?v=2`.
- Tests: `tests/test_review.py`, class `TestPortalReview` (post_install), 9 tests. No JS tests.
- CSS: `review.css` 2,893 lines; timesheet board at 2811-2893 (`.dtable`, `.dtag.*`, `.daybatch`); many breakpoints.

## 3. What to build

### 3.1 Board is the home view, opens on today
- First load lands on the Timesheets board with period = `session.today`, mode Day. Remove the "month of the first
  To-review record" default for the board.
- **Filter row** (one card, as in the mock-up): date box first (previous / label / next; label shows e.g.
  "Fri 18 Dec 2026" with a "Today" tag, and opens the existing calendar dialog on ONE click), a Day | Week | Month
  switch, the team picker, search, and "Back to today" when anything differs from the default. Arrows step by the
  current mode. Remove the old top-right date and team buttons from the header (they move here). The same filter row
  serves the other tabs too (To review / Waiting / Reviewed keep their own period behaviour: when the user goes to
  one of those tabs for the first time keep today's default period logic for them, i.e. month of first open record).
- **Keep the four top tabs** (Timesheets, To review, Waiting, Reviewed) and all their current behaviour. They are
  the only way to reach reviewed history, reopen, waiting items. Rename nothing.
- **Backlog line** (yellow, as mock-up): number of To-review records (status 0, current team filter) dated before
  today, across N dates, with "Show them all" → goes to the To review tab with a period covering the earliest such
  record to today. Hide when zero.
- **Counters** replace the sub-filter chips All days / Ready / Check first / Waiting / Confirmed: four clickable
  tiles — Needs review (`check`), Ready to confirm (`ready`), Waiting (`wait`), Confirmed (`yes`) — plus the
  progress card ("X of Y days done", ring). Click filters, click again clears. Keep "Repeated issues" as a button in
  the table toolbar (same behaviour as today).

### 3.2 Rows
- Row layout and status pills as in the mock-up (employee, date column only in multi-day periods, clock in → out
  with the small timeline bar, Normal, Break, Overtime, status pill, actions). Use the existing kind labels (js:70-80)
  as the pill text for `check` rows.
- **Clicking anywhere on a row opens the day** (keyboard: Enter). `check`/`wait` rows that have a review record open
  the **review drawer** (3.4) directly. Rows without a record open the existing day-summary (`seeDay`) dialog.
- **One-click Confirm** on each `ready` row: sends `confirm_days` for that one row immediately (no dialog), shows a
  toast "<name> · <date> confirmed" with **Undo**. Tick boxes + "Select all ready (N)" + the dark batch bar stay; the
  batch bar's Confirm keeps the existing "Confirm attendance?" dialog (`askDays()`), then a toast with Undo.
- **Confirmed rows** show a quiet "Reopen" action. Undo and Reopen both use a new server op (3.6).
- **Late tag**: when the row's calculation has `late_minutes` ≥ the first band that deducts (i.e. `ded > 0`) or any
  late minutes with a deduction, show the red tag next to the times: "15 min late · −30 min". If late but no deduction,
  show nothing on the row. Data from 3.6.
- Paging: keep 50 + "Show 50 more".

### 3.3 Calendar view (week and month)
- In Week and Month a "Calendar | List" switch appears (default Calendar). Calendar = table, one line per person,
  one square per day, coloured by state with a glyph as in the mock-up (confirmed ✓, needs review !, waiting …,
  ready blank-purple, no row grey). Sticky first column. Click a square = same as clicking that row. Click a date
  header = switch to Day on that date. Legend below. Show 50 people, then "Show 50 more". Counters/filters dim
  non-matching squares (opacity) rather than hiding people.
- Phone width: the table scrolls sideways inside its card; the page itself must not scroll sideways.

### 3.4 Review drawer (replaces "summary dialog → Open review → full workspace" from the board)
- Opening a flagged day from the board shows the existing review detail (`drawDetail`/`displayDay` output and ALL its
  role actions and rules: clock-in/out pickers, clock records, shift change, overtime minutes, reason, history,
  Skip, Ask for help, Return to team, Publish shift, Approve correction, Send correction / Confirm shift / Suggest
  change) inside a right-side drawer over the board (full-screen sheet on phones), instead of switching tab.
  Simplest safe approach: let the detail render into a target container that is either the workspace pane (tabs
  0–2, unchanged) or the drawer. Do not duplicate the detail logic.
- Calmer layout inside the drawer, same data: (1) header: avatar, name, code · team · date, "n of N", previous /
  next, close; (2) a one-sentence **verdict banner** in plain words by kind (examples: "No clock records for this
  day", "Clocked in at 07:28 but never clocked out", "Clocked in 52 min after the shift started"); (3) times + planned
  shift + the big timeline with legend; (4) three result tiles Normal / Unpaid break / Overtime to request;
  (5) the **rules box** (3.5); (6) "How were these hours counted?" and "Clock records (n)" as collapsed sections;
  (7) Reason with one-tap chips that fill the reason text ("Forgot to clock", "Clock machine was down", "Worked at
  another site", "Shift was swapped") plus the text box; (8) sticky footer: Skip for now · hint saying what is missing
  · primary action. Keep the existing validation (both times, reason, overtime minutes when flagged, stale guard).
- Previous / next and "Skip for now" move through the `check` rows of the current board list. After a successful
  save, show the toast and open the next `check` row; if none, close and refresh the board.
- Esc and clicking the scrim close the drawer; ← / → move when focus is not in a field. On close, refresh only what
  changed (do not refetch the whole period if avoidable — at minimum refetch once, not per render).

### 3.5 Rules, shown not hidden — only real rules
- **Rules box in the drawer** "What the rules do to this day": the lateness bands for THIS person's policy and
  category as a row of steps (label = minute range, value = hours taken off), the step that applies lit up (green if
  no deduction, red otherwise), then one sentence: "<N> min late. <effect>. Paid normal time is <X>." or "On time.
  Nothing is taken off." Wording of the effect must follow the band's real meaning — read the `pay_late_minutes`
  field help and `engine.py` and describe exactly what the engine does (whether the late minutes themselves are paid,
  and the additional hours deducted). It must update live from the `preview` result as the manager edits the time.
  If the policy has no bands, show only the sentence and no steps.
- **"Rules" button** in the table toolbar → dialog "Rules used on this screen": for each policy in scope, the bands
  for workers and for managers, and the shift break rules, in plain words. Intro line: "These come from your
  company's attendance settings." Show nothing that the engine does not really do. No customer names hard-coded;
  policy/shift names come from data.
- **No attendance-allowance rule** anywhere.

### 3.6 Server
- `timesheets`: stop scanning the whole history — bound the `_list`/flag lookups to what the requested range needs
  (keep results identical for the range), call `_pb_excused_dates()` once. Add per row: `late` (minutes, int) and
  `ded` (additional deduction in minutes, int) from the already-parsed calculation JSON (null when the calculation
  is not current), and `pol` (policy id) + `cat` (category). Add to the response `rules`: `{<policy id>: {name,
  bands: {worker: [{min, max|null, hours, pay_late}], manager: [...]}, shifts: [{name, break_start, break_hours,
  second_break_start, second_break_hours, normal_hours}]}}` for policies appearing in the rows only.
- `preview`: also return `late` (minutes) and enough to light the step (`pol`, `cat`, or the band index).
- New op `unconfirm_days {items:[{id}]}`: same scope check as `confirm_days`; deletes the current
  `pb.team.day.confirmation` for those roster ids so the day returns to `ready`. Attendance managers may undo any
  confirmation in scope; a team manager only their own. Returns `{count}`. Refuse (clear plain-English error) when the
  day is locked/closed. Follow how the module writes its other audit/history, if it has one for confirmations.
- Client: do not reload the sheet on every `render()`; cache by `from|to|team` and reload only when that key changes
  or after an action that changes rows.
- Keep the 24,000-char payload rule working for the new op (cap items like `batch` does, or follow `confirm_days`).

### 3.7 Housekeeping
- Update the "Quick guide" content (`guide()`) to describe the new layout in very easy English + Vietnamese.
- Bump `review.js?v=` and `review.css?v=` in `portal.xml`, and the manifest to `19.0.1.2.0`.
- `grep -ril "attendance review" pb_learn* docs/learn* 2>/dev/null` — if lessons describe this screen, list them in
  your report (do not edit them).

## 4. Rules that bind every user-visible string (owner's standing rules)
- **The word "Odoo" must never appear in anything a user can see.** Technical identifiers are untouched.
- Very easy English, short sentences, for a reader new to payroll software. Every new string through
  `t(english, vietnamese)` with a real Vietnamese translation, like the rest of the file.
- No customer names, rollout notes or internal terms in labels. No raw JSON, field names or codes on screen.
- Premium Payobook look: reuse the file's tokens, Inter, existing icon helper. Contrast ≥ 4.5:1 for normal text
  (3:1 large). Visible keyboard focus. Works at 1440, 768 and 390 px with no sideways page scroll.
- Useful empty, loading and error states (the error state must keep the filter row usable).

## 5. Safety limits / out of scope
- Do not touch other modules, the release tools, or `docs/deploy/`. No data migrations.
- Do not change what `confirm_days`, `save`, `approve`, etc. write, beyond what is listed.
- Do not remove any existing role action or validation. Do not rename existing global functions used by inline
  handlers unless you update every caller.
- Phase 2 items (leave etc.) are out.

## 6. Checks (number them in your report)
1. `node --check pb_me_attendance_review/static/src/review.js`.
2. `python3 -m py_compile` on changed Python files.
3. Add tests to `tests/test_review.py`: `unconfirm_days` (admin, team manager own vs other's, out of scope refused),
   timesheet rows carry `late`/`ded`/`pol`/`cat`, `rules` payload shape, and that the bounded lookup returns the same
   rows for a range as before for a fixture with flagged days outside the range. Try to run the module's tests on
   the local machine: see `~/odoo19/README.md` for how the local copy is started; use ONLY a throwaway local
   database you create for this (name it `attreview_test`), never an existing one. If you cannot run them, say so
   plainly — do not claim they pass.
4. Every inline `onclick="fn(...)"` in the generated HTML names a function that exists (write a quick script that
   extracts handler names from `review.js` strings and checks they are defined).
5. Grep: no user-visible string contains "Odoo"; every new English string has a Vietnamese twin.
6. `git diff --stat` shows only `pb_me_attendance_review/` (and nothing else).

## 7. Report (400 words or fewer)
What you built against 3.1–3.7, anything you deliberately did differently and why, results of checks 1–6 with the
real output for tests, anything you could not verify without the running system, and any decision you think the
owner must make. Long detail goes in `docs/handovers/attreview/V2_PHASE1_REPORT.md`.
