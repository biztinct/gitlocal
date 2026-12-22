# ATTREVIEW V3-C — make the month view fast for large clients

Builder: Opus 5.5, high. You were started by another agent: do this brief, do not ask anyone to pick a route, do not
start agents of your own. Do NOT commit, push, deploy, or touch any server. Work only in
`/Users/adity/Documents/GitHub/gitlocal-attreview3-speed` (branch `attreview-v3-speed`).
A second worker is changing the same module in another folder (part-day leave: `review.py` `_leave_*`, the leave
panel in `review.js`). Stay out of those parts so the two merge cleanly.

Background: `docs/handovers/attreview/V2_PHASE1_BRIEF.md`, `V2_PHASE1_REPORT.md`.

## 1. Goal and measure of done
Portal Attendance review (`/my/team/attendance`, module `pb_me_attendance_review`), Timesheets board. Choosing
"Month" asks the server for every roster row of the month in one call (op `timesheets {from,to}`). A large client
has about 450 staff = about 13,500 rows a month; the screen then takes many seconds. On the 150-staff local demo
the month call took about 1.3 s server time (today 0.15 s, week 0.5 s).
Done means, measured on a local copy scaled to about 450 staff × 31 days (see 4):
- month call server time ≤ 1.5 s warm (state the before and after numbers; if you cannot reach it, give the best
  number, the profile and what blocks you),
- the query count of `_team_sheet` does not grow with the number of rows (a constant number of queries, proven by a
  test),
- the response for the same data is IDENTICAL to today's (same rows, same fields, same counters) unless 3.3 applies,
- first paint in the browser after the data arrives ≤ 300 ms for the month (it renders 50 rows at a time already).

## 2. Verified facts (do not work these out again)
- `pb_me_attendance_review/sheet.py`: op `timesheets` in `_handle` 233–247 (`Shift.search` at ~243, range capped at
  62 days ~241); `_team_sheet` 68–212 with lookups at 75 (`pb.timesheet.freeze`), 76 (`pb.wf.lock`), 77
  (`hr.attendance.correction`), 81 (`hr.overtime.request`), 86 (`pb.team.day.confirmation`), 90
  (`rows._pb_day_punches()`), 91 (`rows._pb_excused_dates(points)`), 92 (`self._flags(...)`), 93 (`pb.work.rules`),
  96 (`pb.work.recalculation`), 100 (`hr.shift.planning`); per-row loop 111–212 reading `r.employee_id`,
  `r.shift_template_id`, `r.pb_policy_id`, `r.pb_attendance_id`, `att.check_in/check_out`, calling `proposal()` per
  row, `prior.create_uid.name`, `emp.pb_attendance_category`. `_rule_book` 215–231.
- `review.py` `_flags` 136–: searches at ~148, 150, 153, 158, loop ~167, and a SECOND `rows._pb_excused_dates()` at
  ~168 (the sheet already computed it at sheet.py:91).
- `review.js`: `loadSheet` 2175–2190 = one `api("timesheets", {from,to})` for the whole period, cached per period;
  `sheetLimit = 50` (369; reset at 2139, 2260, 2292, 2487); slices at 2330 (days) and 2404 (people); "Show 50 more"
  at 2423. The cap is render-only; the server returns all rows.
- No query-count test exists in the module.
- Line numbers moved by a line or two after commit 62f629cf3; search by name.

## 3. What to do
3.1 Measure first. Profile the month call on the scaled copy (cProfile or `--log-sql`/query counter in a shell
script, kept in the scratchpad, not in the repo). Write the top costs (time and query count) into your report
before changing anything.
3.2 Remove the waste on the server without changing the answer: one batched read per model instead of per-row
record access (prefetch / `search_read` / `read_group` / dict lookups), compute `_pb_excused_dates` once and pass it
on, avoid per-row `proposal()` work that the list does not need (only if the output stays identical), resolve user
names in one read, avoid recomputing stored computes. Keep access rights exactly as they are (same `sudo()`
boundaries, same record rules, same team scoping) — never widen what a reviewer can see.
3.3 Only if 3.2 cannot reach the target: slim the payload or split the month into a light summary + on-demand
detail. This changes the contract between `sheet.py` and `review.js`; if you go there, keep the four counters, the
backlog line, the list, the calendar view, search, team and shift filters, one-click Confirm / Undo and the review
drawer all working exactly as now, and describe the new contract in the report. Prefer 3.2.
3.4 Browser side: make sure nothing loops over all 13,500 rows more than once or twice per redraw (filters,
counters, grouping); memoise per period where cheap. No visual change.
- If you add any user-visible text: very easy English with a Vietnamese twin via `t()`; **the word "Odoo" must never
  appear in anything a user can see**. No customer names anywhere.

## 4. Test data
Never touch `attreview_demo` itself. Make your own copy:
`createdb -h localhost -U odoo -O odoo -T attreview_demo attreview_c_demo`, then scale it to about 450 staff with a
month of roster rows and attendance (duplicate the demo staff and their rows with a script in the scratchpad
`/private/tmp/claude-502/s/599099632960/scratchpad/`; demo names only). Local run command pattern (ports 8494/8794
only): `cd /Users/adity/odoo19 && ./venv/bin/python odoo/odoo-bin -c odoo-local.conf
--addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview3-speed
-d <db> --http-port=8494 --gevent-port=8794` (see `~/odoo19/README.md`; `export
PATH=/opt/homebrew/opt/postgresql@16/bin:$PATH` if psql tools are missing). The demo logins file is gone: set a new
local password for one demo attendance manager through the local shell and write it ONLY to
`/private/tmp/claude-502/s/599099632960/scratchpad/attreview_c_login.md`, never in your report.

## 5. Files
In scope: `pb_me_attendance_review/sheet.py`, the non-leave helpers it calls in `review.py` (`_flags`), the sheet
loading/rendering parts of `static/src/review.js`, new test file `pb_me_attendance_review/tests/test_sheet_speed.py`
(+ its import in `tests/__init__.py`). Only if a per-row cost truly lives there, and say why:
`pb_attendance_policy/models/day_evidence.py` (batching only, no rule change).
Do NOT touch: `_leave_*` code, the leave panel, any `__manifest__.py` version, `portal.xml` cache keys (the
orchestrator bumps them), `docs/deploy/PENDING.md`.

## 6. Checks (number them in your report, with real output lines)
1. `node --check` on review.js; `python3 -m py_compile` on changed Python.
2. Sameness: dump the `timesheets` month response (and today, and a week) as sorted JSON from the UNCHANGED code
   (`git stash` or the sibling folder `/Users/adity/Documents/GitHub/gitlocal-attreview2`, read-only) and from your
   code on the same database, for an attendance manager AND a team manager; `diff` must be empty (or list exactly
   the 3.3 contract changes).
3. New tests in `test_sheet_speed.py`: query count of the month call is the same for N staff and 3N staff (build
   the data in the test; use `assertQueryCount` or a counter around the call); output equality for a small fixture.
   All existing tests still pass. Fresh throwaway database `attreview_c_test` with `-i pb_me_attendance_review
   --test-enable --test-tags /pb_me_attendance_review --stop-after-init --log-level=test`, then drop it.
4. Timings table: today / week / month, before and after, 150 staff and ~450 staff, server ms and response bytes,
   warm, median of 5.
5. Browser (chrome tools `mcp__chrome__*`, load with ToolSearch; your own new page; no screenshots left on disk) on
   the scaled copy at 1440 px: month loads, counters right, search, team filter, calendar view, "Show 50 more",
   Confirm + Undo on one row, open one review drawer; no console errors. Report time from click to rows drawn.
6. `git diff --stat` shows only in-scope files. Stop your server and drop `attreview_c_demo` / `attreview_c_test`.

## 7. Report (400 words or fewer)
The profile before, what you changed, the numbers after, real results of checks 1–6, what you could not verify,
anything the owner must decide. Long detail in `docs/handovers/attreview/V3_SPEED_REPORT.md` in your folder.
