# ATTREVIEW V3-B — part-day leave (half day, hours) in the "On leave" choice

Builder: Opus 5.5, high. You were started by another agent: do this brief, do not ask anyone to pick a route, do not
start agents of your own. Do NOT commit, push, deploy, or touch any server. Work only in
`/Users/adity/Documents/GitHub/gitlocal-attreview3-leave` (branch `attreview-v3-leave`).
A second worker is changing the same module in another folder (month-view speed: `sheet.py`, `loadSheet` and the
sheet rendering in `review.js`). Stay out of those parts so the two merge cleanly.

Background (read first, they hold the Phase 2 design and traps): `docs/handovers/attreview/V2_PHASE2_BRIEF.md`,
`V2_PHASE2_REPORT.md`.

## 1. Goal
On the portal Attendance review screen (`/my/team/attendance`, module `pb_me_attendance_review`), the reviewer can
already mark a day "On leave", which sends a normal WHOLE-DAY leave request to the usual approver. Add:
- **Half day** (morning or afternoon) when the chosen kind of leave allows half days.
- **Hours** (from – to) when the chosen kind of leave is counted in hours.
Everything else about Phase 2 stays: same approval path (`_leave_run` / `_leave_route` / `_leave_decide`, no approval
exception, `use_exception=False`), past days allowed with HR told, a team manager's mark counts as their own approval
step, stable message keys through `said()`.

## 2. Verified facts (do not work these out again)
- `pb_me_attendance_review/review.py`: `_no_clock` ~209, `_leave_block` 224–249, `_leave_kinds` 293–298 (drops kinds
  with `request_unit == 'hour'` — that filter is the only thing blocking hour kinds), `_leave_options` 307–323,
  `_leave_decide` 360–376, `_leave_route` 378–, `_leave_run` 423– (calls
  `W._leave_vals(emp, kind_id, row.date, row.date, note=text)` at ~443, no period/hour arguments), `_leave_op` 486–
  (`leave_options`, `leave_preview`, `leave`), ops dispatched ~793–795, `facts.can_leave` set ~782–784.
- `pb_ess_workforce/models/ess_workforce.py`: `_leave_vals` 749–773 → shared builder
  `pb_timeoff/models/timeoff_request.py:98–150` (`_pb_request_vals`). The employee's own request form already passes
  `period_from`, `hour_from`, `hour_to` (ess_workforce.py 925–950, `controllers/portal.py:218`). Reuse that path; do
  not write a second builder.
- hr.leave fields on this build (`/Users/adity/odoo19/odoo/addons/hr_holidays/models/hr_leave.py` 215–226):
  `request_date_from_period` / `request_date_to_period` ('am'/'pm'), `request_unit_half`, `request_unit_hours`
  (computed booleans), `request_hour_from` / `request_hour_to` (Float).
- `pb_attendance_policy/models/day_evidence.py:53–117` `_pb_excused_dates` / `_pb_leave_covers`: an approved request
  clears the attendance day only when it covers the whole day (half-day kind taken as a full day; hour kind covering
  the whole planned shift). A real half day or a few hours never clears the day. Do NOT change this rule.
- `review.js`: `leavePanel` ~2930, `leaveKinds` ~2878, `leaveSum` ~2904, `leaveWaitPanel` ~2966, `loadLeave` ~2803,
  the Worked / On leave step ~1693–1695; UI text helper `t("English", "Tiếng Việt")`.
- Line numbers moved by a line or two after commit 62f629cf3; search by name.

## 3. Design
3.1 Server
- `_leave_kinds`: keep hour kinds. Each kind in `leave_options` carries its unit: `day`, `half_day` or `hour`, plus
  the planned shift start/end for that day (for the hour pickers' defaults and limits) and, when the day has clock
  records, the clocked in/out times.
- `leave_preview` and `leave` accept `part`: `full` (default, today's behaviour), `am`, `pm`, or `hours` with
  `hour_from`, `hour_to` (floats, 0–24, from < to, quarter-hour steps accepted). Validate on the server:
  `am`/`pm` only for a half-day kind; `hours` only for an hour kind; a `day` kind takes `full` only; an hour kind
  must be given hours (no `full`). Hours must lie inside the planned shift when there is one. Refuse with plain
  message keys otherwise. Pass the values through `_leave_vals` → `_pb_request_vals` exactly as the employee form does.
- **When is the choice offered.** Today: only when the day has no clock records. New rule:
  - no clock records → whole day, or part day where the kind allows it;
  - clock records exist AND the counted hours are short of the planned shift → part-day only (`am`, `pm`, `hours`);
    whole day stays refused. If no kind the person can use allows part days, do not offer the choice.
  - If the chosen hours overlap time the person was clocked in, the preview returns a WARNING (not a refusal), e.g.
    "These hours overlap time already clocked in." The reviewer can still send.
- After a part-day request is sent the day is NOT put into the "waiting for leave" state that hides it (it will not
  be cleared by approval). Instead the day keeps its normal review state and its detail carries a `leave_part` fact:
  kind name, part (morning / afternoon / 13:00–17:00), state (waiting / approved / refused). A second part-day
  request overlapping the first is refused by the normal overlap check — surface that message plainly.
- Find out and REPORT (do not change): once a part-day leave is approved, does the day's lateness / short-hours
  result take it into account anywhere (`pb_attendance_policy/engine.py`, `pb_work_rules`, payslip inputs)? One
  paragraph with file:line. This becomes an owner question if the answer is "no".
3.2 Screen (`review.js`, `review.css`)
- In the leave panel, after a kind is picked: half-day kind → three choices "Whole day / Morning / Afternoon"
  (segmented buttons, same look as existing choice cards); hour kind → "From" and "To" time boxes
  (`<input type="time" step="900">`), prefilled with the gap between the planned shift and the clocked time when
  that is obvious, else the planned shift. Day kind → nothing extra. No preselected kind (Phase 2 rule).
- The summary line (`leaveSum`) says what will be sent, e.g. "Half day (afternoon) of Annual leave on Tue 10 Nov"
  or "Annual leave 13:00–17:00 on Tue 10 Nov", plus balance after, in the unit of the kind.
- In the review drawer for a day with `leave_part`: one quiet line under the timeline, e.g.
  "Leave: afternoon, Annual leave — waiting for approval".
- Very easy English, short sentences; every new English string has a Vietnamese twin through `t()`/`said()`.
- **White-label rule: the word "Odoo" must never appear in anything a user can see** (labels, messages, errors,
  .po). Technical identifiers and comments are fine.
- No customer names anywhere; demo data uses demo names only.

## 4. Files
In scope: `pb_me_attendance_review/review.py`, `portal.py`, `static/src/review.js`, `static/src/review.css`,
new test file `pb_me_attendance_review/tests/test_leave_part_day.py` (+ its import in `tests/__init__.py`).
Only if truly needed, and say why: `pb_ess_workforce/models/ess_workforce.py` (`_leave_vals` signature pass-through).
Do NOT touch: `sheet.py`, `loadSheet`/sheet rendering in review.js, `pb_attendance_policy`, `pb_timeoff` logic,
any `__manifest__.py` version, `portal.xml` cache keys (the orchestrator bumps them), `docs/deploy/PENDING.md`.

## 5. Checks (number them in your report, with real output lines)
1. `node --check` on review.js; `python3 -m py_compile` on changed Python.
2. New tests: half-day am and pm request on a half-day kind → hr.leave with the right period, state confirm, right
   employee/date; hour request → right `request_hour_from/to`; `am` on a day kind refused; `hours` on a half-day kind
   refused; `full` on an hour kind refused; hours outside the planned shift refused; clocked-but-short day: part-day
   allowed, whole day refused; overlap-with-clocked gives a warning in preview and still sends; day not hidden after a
   part-day send and detail carries `leave_part`; approved part-day does NOT excuse the day; out-of-scope employee
   refused; team-manager path still marks their own step. All existing tests still pass.
   Run on a fresh throwaway local database, then drop it:
   `export PATH=/opt/homebrew/opt/postgresql@16/bin:$PATH` if needed; `dropdb -h localhost -U odoo --if-exists
   attreview_b_test && createdb -h localhost -U odoo -O odoo attreview_b_test && cd /Users/adity/odoo19 &&
   ./venv/bin/python odoo/odoo-bin -c odoo-local.conf
   --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview3-leave
   -d attreview_b_test -i pb_me_attendance_review --test-enable --test-tags /pb_me_attendance_review
   --stop-after-init --log-level=test --http-port=8493 --gevent-port=8793 > <scratch log> 2>&1`
   (see `~/odoo19/README.md`). Use ports 8493/8793 only; other workers use other ports.
3. Every function named in an inline `onclick` exists.
4. grep: no "Odoo" in any user-visible string you added; every new English string has a Vietnamese twin.
5. `git diff --stat` shows only in-scope files.
6. Browser: copy the local demo (`createdb -h localhost -U odoo -O odoo -T attreview_demo attreview_b_demo`), run it
   on port 8493 with your folder, give a half-day kind and an hour kind with balances to a few demo staff, and walk
   the new panel at 1440 px and 390 px (chrome tools `mcp__chrome__*`, load with ToolSearch; your own new page; no
   screenshots left on disk). The demo logins file is gone: set a new local password for one demo attendance manager
   through the local shell and write it ONLY to
   `/private/tmp/claude-502/s/599099632960/scratchpad/attreview_b_login.md`, never in your report. Stop the server
   and drop `attreview_b_demo` and `attreview_b_test` when done. Never touch `attreview_demo` itself.

## 6. Report (400 words or fewer)
What you built per 3.1/3.2, real results of checks 1–6, the answer to the "does approved part-day leave change the
day's result" question, what you could not verify, any owner decision needed. Long detail in
`docs/handovers/attreview/V3_LEAVE_REPORT.md` in your folder.
