# TIMESHEETS stage 2 — fix round 2 (the last one)

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server.** Work only in `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc`
(branch `timesheets-s2`, stage 2 uncommitted). Local system `~/odoo19`; walk DB
`ts_s2_walk` (keep it, upgrade it); your own DBs `ts_s2f2_*`, dropped at the end.

Read first: `docs/handovers/timesheets/STAGE2_CHECK2.md` (the findings, with
files and lines), then `STAGE2_FIX_BRIEF.md` and the "Fix round 1" section of
`STAGE2_REPORT.md`.

Standing owner rules: the word "Odoo" never appears in any user-visible string
(technical identifiers untouched). All user text in very easy English, short,
with a Vietnamese translation in the module's `vi_VN.po`. Do not add helper
text the screen does not need.

## Fix

**F1 (check finding 1).** A line manager converting ONE row to leave in a
company that uses leave approval paths is wrongly told nobody else can approve,
and the save button is disabled. The pre-save check (`_route_block`,
`attendance_day_actions.py` ~560, with `leave_path_adapter.py` ~40) runs on an
unsaved request and does not know the filer. Make the prediction use the real
filer (the manager) so it gives the same answer the real save gives (skip "Their
manager", go to the next step). It must still block, saving nothing, when the
real save would leave the manager approving their own filing. Single row, bulk
and direct call must agree. Tests: leave-path company with manager step +
HR step (allowed, routed to HR, manager cannot approve); manager step only, no
backup, self-approval forbidden (blocked, nothing saved); no-path company.
Prove it in Chrome on a leave-path company: button enabled, saved, row shows
waiting.

**F2 (finding 2).** `_leave_plain` matches English words. Do not match on
translated text at all: decide the case from facts (balance, overlap, kind not
allowed, access) or from exception type/args evaluated with `lang` forced to
`en_US`, then build our own translated sentence. Dates in every sentence use the
same format as the row (`Mon 14 Dec` style, in the user's language). Test in
`vi_VN`: no balance, overlap, kind not allowed.

**F3 (finding 3 — older, already LIVE, serious).** One person with two unworked
shifts on the same day blanks the whole Exceptions screen for HR and the line
manager (both rows get the same identifier, `attendance_fix.py` ~643). Fix the
identifier so every row is unique and stable (include the shift), check every
place that reads or parses that identifier (fix_times, undo, withdraw, day
actions, JS `t-key`s, bulk selection, focus move). "Mark as day off" then acts
on the shift of the row it was pressed on; pressing it on each row cancels each.
Absent and convert to leave are per DAY: doing one clears both rows of that day,
and undo brings both back. Tests for all of it, plus a Chrome check with a
two-shift day (screen loads, both rows usable).

**F4 (finding 4, minors).**
- The "how it was done" record of a day off must be truthful when run with full
  rights from server code (or refuse `env.su` as stage 1's direct apply does —
  prefer refusing).
- Lesson text: remove/replace "Nobody can change their own day here" with what
  is true; "their own team" → direct reports. English and Vietnamese.
- Absent or leave attempted on a paid public holiday (stale screen / direct
  call) returns the holiday sentence, not "Someone already dealt with this day".
- Undo refusal must not hint that a record exists for someone who may not see it:
  one neutral sentence.
- Leave kinds are not listed for an archived person (refuse as for no access).

Leave alone (older, noted for the owner): half-day public holiday counted as a
full day; phone width; "What's new" raw date; two-step companies where the
filing manager is first approver.

## Prove

- New tests pass; the eight suites (`pb_attendance_flow`, `pb_attendance_policy`,
  `pb_close`, `pb_time_hub`, `pb_timeoff`, `biz_approval_workflow`,
  `pb_me_attendance_review`, `pb_ess_workforce`) show the same 18 old failures
  by name and nothing new.
- Stage 1 flows (fix times, undo, withdraw, approval) still pass after the
  identifier change.
- Chrome at 1440 px as HR officer and line manager; console clean; delete
  screenshots.
- Bump manifest versions of every module you change.

Append a "Fix round 2" section to `STAGE2_REPORT.md`. Final message to me: what
was done per item, test counts, anything not done and why, modules + versions.
