# ATTREVIEW V5-A — month view: light summary first, detail on demand

Worker brief. You build and test; you do NOT commit, push, deploy, or start agents. Report in ≤400 words.

## Goal
Portal screen `/my/team/attendance` (module `pb_me_attendance_review`). On live, a client with 597 staff waits
4.5 s for the month view: the `timesheets` op (`sheet.py` `_handle` → `_team_sheet`) answers 13,553 full rows,
7.2 MB of JSON, 4.1 s server time. Day (0.7 s) and week (1.4 s) are fine.
Make the month usable fast: **server ≤ 1.5 s warm and payload ≤ 1.5 MB for 450 staff × 1 month on the local
copy** (earlier full figure there: ~3.4 s, 7.4 MB), with nothing the user can see or do lost.

## Approach (decide details after profiling; say what you chose and why)
1. Profile first (`V3_SPEED_REPORT.md` in this folder lists what was already done and what was left alone,
   e.g. `_leave_mark` one query per leave day).
2. A light answer for long periods (say > 7 days): one compact record per day holding only what the board,
   calendar, counters, filters, search, selection and bulk confirm need (id, person, date, state, version if
   bulk confirm needs it, the few figures shown in a cell/row). Prefer arrays over repeated keys. Skip work that
   only the full row needs, if profiling shows it costs.
3. Everything else is fetched when needed: opening a day (the drawer already calls `detail`), expanding a
   person, or a list page. A small op that returns full rows for given ids/person (same scope checks as
   `timesheets`: `_scope`, `_domain`) is fine. The client merges full rows over light ones.
4. Day and week views keep the present full answer, byte-identical.
5. `confirm_days` / `unconfirm_days` server checks are unchanged (they recompute; never trust the client).
6. Bump the cache keys in `portal.xml` and the manifest version (now 19.0.1.5.0 → 19.0.1.6.0).
Another session added `days.js` / `days.css` / `day_changes.py` ("Attendance review on any day"); keep them working.

## Bounds
- Only `pb_me_attendance_review`. Do not touch `_leave_*` in `review.py` or `leaveKinds` in `review.js`
  (another worker is there). No rule change: states, counters and versions must equal the full answer's.
- White-label rule: the word "Odoo" must never appear in any user-visible string. Customer-facing text in very
  easy English; new strings need Vietnamese and Indonesian in the file's existing `t(en, vi, id)` style.
- No passwords, customer names or customer data in code, tests or the report. Demo names only.

## Test set-up (local only, never the server)
- Server: `/Users/adity/odoo19`, `./venv/bin/python odoo/odoo-bin -c odoo-local.conf --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview5`
  on your own port (8171) with `-d <your db>`.
- Demo DB `attreview_demo` (150 staff): NEVER modify; copy with `createdb -T attreview_demo attreview5a_demo`
  and scale your copy to ~450 staff as the V3 speed work did. Name every DB `attreview5a_*`; drop them and stop
  your server at the end. Set your own local test password in your scratch folder and delete it after.
- Scratch folder (yours only, delete only your own files): `/private/tmp/claude-502/s/599099632960/scratchpad/v5speed`

## Measure of done
1. Timings + bytes table: today/week/month, 150 and 450 staff, before and after (median of 5, warm).
2. Proof of sameness: for the month, every light record's state/version/counters equal the full row's
   (script over both demo sizes, admin and a team manager); day and week dumps byte-identical to before.
3. Tests: add tests for the light answer and the detail op (scope: a manager cannot fetch another team's rows);
   run the module's tests on a fresh DB; give counts. (`TestAttendanceFlow` 07/08 fail on base; ignore.)
4. Chrome at 1440 and 390 px on the 450-staff month: counters, search, team filter, calendar, list, Show more,
   select all, Confirm + Undo, drawer + next, On leave cells, colour key; console clean; click-to-drawn time.
   Remove any screenshots.
5. Report: what you chose, table, checks with real results, what you did not check, anything left.
