# TIMESHEETS stage 5 — third check (after fix round 2)

You are an independent checker. You did not build this. Do not trust the builder's report: prove or break it.

## Where
- Worktree: `/Users/adity/Documents/GitHub/gitlocal-timesheets-s5` (branch `timesheets-s5`). The fix round 2 commit is the tip (`git log --oneline -5`). Main is `origin/19.1`.
- Read first: `docs/handovers/timesheets/STAGE5_CHECK2.md` (the second check, two BLOCKS findings) and the "Fix round 2" section of `docs/handovers/timesheets/STAGE5_REPORT.md`.
- Local Odoo 19: `~/odoo19`; base database `or8_walk`; the builder's walk database `ts_s5_walk` (do not change it — copy it under a new name of your own and drop your copies at the end).

## What to check
1. **BLOCKS 1 of check 2 — undoing a later punch import must only remove what that import alone caused.** Core change: `pb_clock/models/clock_pairing.py` (`_arrivals`, the per-source loop in `_pair_employee`, `pb_pair_skip`) and `pb_clock/models/import_batch.py` (foreign-punch refusal in the plan, `_loose_punches` check after applying, `UndoRefused`). Re-run check 2's three reproductions yourself, then try to break it:
   - two files, same person, same day and adjacent days, both uploaded before pairing runs; then undo B; then undo A;
   - three files in a row; file + door-machine punches; night shift across midnight; double taps split across files; a file that brings an OLDER day than one already paired;
   - `pb_pair_skip` recursion: does pairing one source at a time give the SAME final attendance records, hours, overtime and exceptions as pairing everything at once did before this round, when there is NO undo? Compare against `origin/19.1` behaviour on the same punches (a regression in ordinary pairing is a BLOCK);
   - the pairing job without any import (door machine only): unchanged? `with_context(pb_import_noting=[])` is now always set — any side effect?
   - a refused undo leaves the database byte-for-byte as before (rolled back), and the sentence names person and day, with no word "Odoo";
   - speed of pairing with several sources (the builder says unchanged).
   For every undo case compare with a control where only the staying file(s) were imported: attendance records, worked hours, overtime, exceptions, punch states.
2. **BLOCKS 2 — above 400 people the path-to-payroll strip shows the full "to fix" count on every tab** (`pb_time_hub/models/payroll_path.py`, `pb_attendance_flow/models/attendance_cockpit.py`). Make >400 people with things to fix; the strip, the Exceptions badge and the Hours grid must agree for week / fortnight / month, with and without a person filter and a search. The Exceptions tab must say how many people it is not showing. Time it.
3. The smaller items: no old number on tab switch ("–" until the count arrives); "pay must be calculated again" only when a payslip was actually calculated; focus, "This import was undone" panel, no footer after an undo.
4. **Regression**: run the nine touched suites on `origin/19.1` and on the tip and compare failures BY NAME (the builder says 825 vs 871, the same 45 older failures). Module upgrade clean. Stage 4 figures (Hours grid totals, Excel) unchanged for one busy month.

## Rules
- Do not edit product code. Do not commit, push, deploy or start agents. Never touch the live server.
- **Simple commands only** (a pop-up pauses the work otherwise, and nobody is there to approve): write every script as a file with the Write tool in your own folder `/private/tmp/claude-502/s/140109398410/scratchpad/s5check3/`, then run it with one short plain command. No long heredocs, no inline file rewrites, no chained `rm`, no `&`.
- White-label rule: the word "Odoo" must never appear in anything a user can see (labels, messages, exports, `.po` msgstr). Report any you find. Technical identifiers are fine.
- Remove screenshots and your database copies at the end.

## Report
Write `docs/handovers/timesheets/STAGE5_CHECK3.md`: verdict **ship** or **fix first** on the first line; each finding with BLOCKS / follow-later, exact reproduction, file and line; what you proved held; test counts with names of failures. Then give me a short summary.
