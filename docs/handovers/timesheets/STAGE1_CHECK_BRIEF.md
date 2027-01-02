# TIMESHEETS stage 1 — independent check brief

You are a checker, not the builder. You did not write this code. Do not trust the builder's report:
test every claim you rely on. Do not commit, push or deploy. Do not start agents of your own.

Worktree: `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc` (branch `timesheets-s1`, changes are
uncommitted; `git diff` + `git status` show them). Read first, in `docs/handovers/timesheets/`:
`SHARED_NOTES.md` (rules + local test recipe), `STAGE1_BRIEF.md` (what was asked, numbered checks),
`STAGE1_REPORT.md` (what the builder says). Local walk database kept by the builder: `ts_s1_walk`.

## What to check, in this order of importance

1. **Who may apply a fix at once (security).** Read `pb_attendance_flow/models/attendance_fix.py` and the
   diff of `attendance_cockpit.py`, `attendance_correction.py`, `attendance_exception.py` line by line.
   Try to break it, by reading and by writing throw-away tests or shell calls on a COPY of the database:
   - a plain employee or a line manager calling `fix_times`, `undo_fix`, `withdraw_fix` directly over RPC
     with crafted items (other people's employee ids, attendance ids, another company's ids, own day,
     a locked/closed day, a `direct` style flag, huge batches, bad time strings);
   - HR fixing their own day; undo by another user, after 10 minutes, after the punch changed;
   - every `sudo()` the diff adds: what can a caller read or write through it that they could not before?
     The builder widened the line-manager cohort to "self + direct reports" and added sudo reads of the
     employee name: confirm no leak of other employees, other companies, or private fields;
   - confirm `_approval_can`, the generic approval engine (`biz_approval_workflow`) and the route data
     are unchanged, and that `_apply_direct` cannot be reached except by the officer check on someone
     else's day;
   - per-row savepoint: one failing row must not roll back or half-apply the others;
   - time zone: picked wall-clock time → stored UTC, including a night shift that ends the next day and
     a daylight-saving zone (e.g. Australia/Sydney on a change-over day).
2. **Regressions.** Re-run the five suites the report names on the base and on the change, and confirm
   the "same four failures before and after" claim yourself. Say whether those four are truly old.
3. **The brief's numbered checks.** Go through each one and mark pass / fail / not checked, with proof.
4. **Screen**, in Chrome on the local copy at 1440 and 1280 px, as HR, as a line manager and as an
   employee: fix one row with the picker, a missing clock-out, "Use shift times", ticked rows, Undo,
   waiting / stuck / Withdraw / Review, empty state, an error row, keyboard only. Read the text on
   screen: no "Odoo", no 24-hour times, no raw timestamps or record numbers in the new rows, empty time
   boxes truly blank (no placeholder time, no suggested time), no helper sentences the owner removed
   ("Did not work that day?", "Type a time, like 730a"), no "Fix N at once" suggestion cards.
   Measure contrast of new text. Check the console. Delete any screenshots you make.
5. **Other screens that use the changed files**: the standalone Attendance flow screen, the corrections
   list and composer, the Time hub's other tabs still load; `pb_wf_kit` styles did not shift other screens.
6. Translation file sanity and no user-visible "Odoo" in any new string (code identifiers are fine).

## Report

Write `docs/handovers/timesheets/STAGE1_CHECK.md`: a table of findings, most serious first, each with
file:line, how to reproduce, and severity (blocker / should fix / minor). Then the brief's checks
table, then what you could not check. Fix nothing yourself; drop any database you create (keep
`ts_s1_walk` as you found it — work on a copy). Your final message: the verdict (ship / fix first) and
the findings list in short.
