# ATTREVIEW V4-B — calendar view: a day cleared by approved leave says "On leave", not "No shift"

Builder: Sonnet 5.5, medium. You were started by another agent: do this brief, do not ask anyone to pick a route, do
not start agents. Do NOT commit, push, deploy, or touch any server. Work only in
`/Users/adity/Documents/GitHub/gitlocal-attreview3-speed` (reset to 4582f6ab7). Another worker edits
`pb_attendance_policy` / `pb_time_pay` / `pb_attendance_flow` in a sibling folder: do not touch those.
Keep logs in `/private/tmp/claude-502/s/599099632960/scratchpad/cal/`; delete only your own files. Ports 8494/8794
and databases named `attreview_c_*` only (never touch `attreview_demo`; copy it with `createdb -T`).

## Facts (do not work out again)
- Portal Attendance review, Timesheets board, calendar view. Module `pb_me_attendance_review`.
- `sheet.py` `_team_sheet`: in the row loop, `if number in excused or (not att and status == 'Paid holiday without
  punches' and not flag): continue` (~line 236) — a roster day cleared by approved leave (`excused`, from
  `_pb_excused_dates`) is left out of the answer altogether. That is right for the list and the counters.
- `static/src/review.js` `calendarView(group)` (~2430–2470): a person/day with no row draws
  `<span class="cell c-none" title="… · No shift">`; the legend (`.glegend`) lists Confirmed, Ready to confirm,
  Needs review, Waiting, No shift. UI text helper: `t("English", "Tiếng Việt")`.
- `review.css`: `.cell`, `.c-none`, `.c-yes` … near the `.glegend` rules (~3037+). Cache keys in `portal.xml`
  (`review.css?v=9`, `review.js?v=13`) — do NOT change them; the orchestrator bumps them.
- A response cache per period exists in review.js (`loadSheet`, `forgetShown()`); a query-count test exists in
  `tests/test_sheet_speed.py` and must keep passing (constant number of queries).

## Design
- Server: the `timesheets` answer gains one compact extra key, `leave`: a list of `[employee_id, "YYYY-MM-DD"]` for
  roster days in the asked range that were skipped because approved leave cleared them (the `excused` branch only,
  not the paid-holiday branch), for the same people the caller may see (same scoping as the rows; never widen it).
  No extra query per row. Rows, counters and every existing key stay byte-identical.
- Screen: in the calendar view only, a person/day with no row that is in `leave` draws a new cell `c-leave` with the
  tooltip "<date> · On leave" (`t("On leave", "Nghỉ phép")`), not clickable into a review drawer (same as the empty
  cell today). The legend gains "On leave" before "No shift". Colour: a calm tint from the existing palette that is
  clearly different from the four states and from the empty cell, with a contrast of at least 3:1 against the white
  grid background (measure it), and not colour alone — put a small mark in the cell (e.g. a short dash or "L") the
  way the other states carry ✓ / ! / …. A person whose only days in the period are leave days need not get a grid
  row. Filters, search, counters, list view: unchanged.
- Very easy English; Vietnamese twin for each new string; **the word "Odoo" must never appear in anything a user can
  see**.

## Files
In scope: `pb_me_attendance_review/sheet.py`, `static/src/review.js`, `static/src/review.css`,
`tests/test_sheet_speed.py` or a new `tests/test_sheet_leave.py` (+ import). Nothing else.

## Checks (number them, real output lines)
1. `node --check` review.js; `py_compile`.
2. Tests: a roster day cleared by approved whole-day leave appears in `leave` and not in the rows; a day with
   waiting leave does not; a team manager gets only their own team's leave days; the query-count test still passes;
   rows/counters equal with and without the new key. Full module tests on a fresh database (drop after):
   `export PATH=/opt/homebrew/opt/postgresql@16/bin:$PATH; createdb -h localhost -U odoo -O odoo attreview_c_test &&
   cd /Users/adity/odoo19 && ./venv/bin/python odoo/odoo-bin -c odoo-local.conf
   --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview3-speed
   -d attreview_c_test -i pb_me_attendance_review --test-enable --test-tags /pb_me_attendance_review
   --stop-after-init --log-level=test --http-port=8494 --gevent-port=8794 > <log> 2>&1`
3. Browser (`mcp__chrome__*` tools via ToolSearch, or your own headless Chrome if the shared one is busy; no
   screenshots left on disk): on a copy of the demo (`attreview_c_demo`, upgrade every outdated module first, then
   run on 8494) approve a whole-day leave for one demo person on a roster day, open the calendar view (week) at
   1440 and 390 px: the cell shows On leave with its tooltip, the legend shows the new entry above the grid, nothing
   else moved, no console errors, no sideways scroll. While there, also check two small style fixes already in the
   code: (a) at 390 px, Confirm a ready row in the list — the confirmation message at the bottom must be a small
   bar, not a tall box; (b) in the leave panel in Vietnamese at 1440 px, the kind-of-leave cards wrap by whole
   words (no "Unpai / d"). Report what you saw for each. Set any demo password only in a file in your scratch
   folder, delete it at the end; stop the server; drop your databases and their folders under
   `/Users/adity/odoo19/data/filestore/`.
4. `git diff --stat` shows only in-scope files.

## Report (300 words or fewer)
What changed, real results of checks 1–4, the measured contrast, what you could not verify.
