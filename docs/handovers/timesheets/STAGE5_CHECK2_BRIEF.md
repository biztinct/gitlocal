# TIMESHEETS stage 5 — second independent check (after fix round 1 AND the merge onto stage 4)

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE5_CHECK2.md`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-s5`, branch
`timesheets-s5`: ONE commit "TIMESHEETS S5…" on top of `origin/19.1`, which now
contains stages 1–4 (`git diff origin/19.1` is all of stage 5 plus the merge
work). Local system `~/odoo19`; walk DBs `ts_s4_walk` and `ts_s5_walk` (copy,
never change; logins are described in `STAGE4_REPORT.md` / `STAGE5_REPORT.md`);
your DBs `ts_s5c2_*`, dropped at the end.

**To avoid permission pop-ups that pause you while nobody can answer:** keep
shell commands simple. Write or edit scripts with the Write/Edit tools in your
own subfolder of `/private/tmp/claude-502/s/140109398410/scratchpad` and run
them with a short plain command — no long inline heredocs, no one-liners that
rewrite files, no chained `rm`.

Read: `STAGE5_CHECK.md` (first check, with the two reproductions),
`STAGE5_FIX_BRIEF.md`, and "Fix round 1" and "Merge onto stage 4" in
`STAGE5_REPORT.md` (claims, unproven). The orchestrator also resolved three
small conflicts by hand afterwards (`pb_time_hub/__manifest__.py`,
`time_review.js` around `_loadCounts` — a failed count sets `fix = false` AND
tells the strip; `time_review.xml` — shows "–" when the count failed).

## Prove or break

1. **Undo never loses a worked day (was the blocker).** Re-run the first
   check's two reproductions (stray evening tap joined by pairing + a hand fix
   on another day; and without the hand fix) and invent harder ones: pairing
   that merges across midnight, pairing run later by a scheduled job or by a
   SECOND import, two imports whose pairing touches the same record, a record
   pairing deleted that had a correction / overtime / stage 2 day mark hanging
   on it, restore under the same record id (does anything else — sequences,
   links, computed hours, exceptions — differ after undo?). Snapshot before
   import vs after undo must be identical: clock records, worked hours,
   overtime, exceptions, clock pay figures, payslip fingerprint. When a record
   cannot go back the undo must be REFUSED naming the day, nothing changed.
   The builder says a restored record loses its message history and followers:
   confirm that is all that is lost.
2. **Undo never undoes the wrong thing** (regression of what passed before):
   A then B on the same record; hand-edited / fixed / approved records skipped
   and counted truthfully; two users at once; failure mid-way rolls back.
3. **Pay states.** Day in a confirmed / done / paid payslip → refused; closed
   day → refused with "closed" wording; draft or calculated payslip → allowed,
   confirm says pay must be calculated again, and afterwards the pay run really
   shows it needs recalculating. Try each payslip state the system has.
4. **One count everywhere (was the blocker, and the merge rewired it).** The
   strip, the Exceptions badge and list, the Hours grid "N to fix" and Fix
   chips, the Timeline tiles and the day sheet give the same answer for the
   same period and filters: test each filter (person, department, search), each
   "Show" choice, week / fortnight / month, more than 400 people, page 2 of the
   grid, and tab switches in every order. The merge lets the screen hand its
   number to the server for the strip — try to make the strip lie with a forged
   or stale handed-over number (by RPC), and check a user cannot learn counts
   for people they may not see that way. Count failure: the grid shows "–" and
   the strip a sensible state. The merge changed WHO counts on the grid ("a
   grid Fix is exactly a row the Exceptions tab lists") — did any cell status
   change versus `origin/19.1` (stage 4 as released)? List differences and say
   whether the new one is right.
5. **Strip steps**: overtime step words and numbers vs the overtime desk
   (including not-yet-sent requests); "Managers only" steps leak no numbers;
   closed / sent to payroll steps vs Close & send to payroll; month view click
   targets.
6. **Stage 4 still intact after the merge**: every hours figure and total
   equals `origin/19.1`; Download Excel and Full report identical to
   `origin/19.1` for the same choices; saved choices; speed for 400 people
   (grid week and month, count call, strip, Excel) vs `origin/19.1`.
7. **Access by RPC** for every new or changed method as employee, line manager,
   other company's HR officer, portal user, and with full rights from server
   code (undo must refuse).
8. **Regression**: suites of `pb_time_hub`, `pb_attendance_flow`, `pb_clock`,
   `pb_close`, `pb_hr_workforce`, `pb_attendance_policy`, `pb_ess_workforce`,
   `pb_mission`, `pb_me_portal` on this code vs `origin/19.1`; failures BY
   NAME (one known date effect: `TestP8Adversarial.
   test_ack_week_only_touches_my_own_shifts` fails only on a Sunday). Upgrade a
   copy from `origin/19.1` code: no new errors; time it. Import of 2,000 rows
   timed old vs new.
9. **Chrome** at 1440, 1280 and 390 px, English and Vietnamese, HR officer:
   import a small file, see it, undo it, see it gone; each refusal; the strip
   on every tab and state; Hours grid with the strip; keyboard only. Compare
   with the mock-up `docs/design/timesheets-redesign-poc.html`; judge "less
   chaos and less for the user to read".
   - **White-label rule (owner, standing): the word "Odoo" must never appear
     in anything a user can see.**
   - Times `07:30 AM`, dates `Mon 14 Dec`; contrast 4.5:1 / 3:1; visible
     focus; no overflow; console errors. Delete screenshots and test files.

## Report

`STAGE5_CHECK2.md`: verdict first (**ship** / **fix first**); each finding
"blocks release" or "can follow later", most serious first, with what you did,
what happened, what should happen, file:line, confidence; what you did NOT
check; test counts and differing names. No passwords.

Final message: verdict, findings in short form, not checked, DBs dropped.
