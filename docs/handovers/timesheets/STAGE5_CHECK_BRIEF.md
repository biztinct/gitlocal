# TIMESHEETS stage 5 — independent check

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE5_CHECK.md`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-s5`, branch
`timesheets-s5`: one commit "TIMESHEETS S5…" on top of stage 4's first commit
(`git diff HEAD~1` is stage 5). Local system `~/odoo19`; walk DB `ts_s5_walk`
(copy it, never change it; logins are described in `STAGE5_REPORT.md`); your
DBs `ts_s5c_*`, dropped at the end.

**To avoid permission pop-ups that pause you while nobody can answer:** keep
shell commands simple. Write or edit scripts with the Write/Edit tools in your
own subfolder of `/private/tmp/claude-502/s/140109398410/scratchpad` and run
them with a short plain command — no long inline heredocs, no one-liners that
rewrite files, no chained `rm`.

Read: `STAGE5_BRIEF.md` (what was ordered, owner rules), `STAGE5_REPORT.md`
(claims, unproven); open the mock-up `docs/design/timesheets-redesign-poc.html`
(Import screen and the path strip) in Chrome to compare.

## Prove or break

1. **Undo is exact and safe (most important: it deletes and rewrites clock
   records, which feed pay).** For both importers
   (`pb_attendance_flow/wizards/attendance_import.py`,
   `pb_clock/wizards/attendance_import.py`): snapshot every `hr.attendance`
   row (and anything derived: overtime lines, worked hours, exceptions, pay
   figures from `pb_attendance_policy`) before an import, import, undo, and
   compare — must be identical for created-only, changed-only and mixed
   imports, including rows the import changed twice, duplicate rows in one
   file, a file that overlaps existing punches, and an import across two
   companies. The builder says unmatched machine records deleted by the pairing
   step are NOT restored — show exactly what is lost, when, and how serious.
2. **It never undoes the wrong thing.** Import A then import B touching the same
   record, undo B: the record goes back to A's value, not to pre-A. Undo B then
   try A: refused. A record edited by hand / fixed on Exceptions (stage 1) /
   with an approved correction, approved overtime, an approved week, or a day
   marked absent/day off/leave (stage 2) after the import: skipped and counted,
   never silently reverted; the confirm numbers equal what really happens. A
   record deleted by someone after the import. Two users pressing Undo at the
   same moment (run two transactions): once only, no half state. A failure in
   the middle rolls everything back.
3. **Closed days.** Any touched day closed or sent to payroll → the whole undo
   refused with one plain sentence, nothing changed. Under stage 3's zone rule a
   night-shift record belongs to the right local day for this check.
4. **Who can.** By RPC as employee, line manager, HR officer of another
   company, portal user, and with full rights from server code (must refuse, so
   a real person is always recorded). The recent-imports list shows only the
   caller's companies and leaks no file contents or other companies' names.
   Forged import ids; an import that is not the latest.
5. **Bookkeeping cost and data.** New tables/fields: access rules, record rules
   by company, growth (rows per import), what happens to old imports on
   upgrade, uninstall safety, the stored "before" values (do they hold anything
   private?). Import time 2,000 rows old vs new (builder: about 7% slower).
6. **Pay.** A pay run computed before the undo: what does it show after, and is
   the user told to recalculate? Can an approved/closed pay figure change?
7. **Path-to-payroll strip.** Every count equals the screen it points to for
   the same period and filters (Exceptions count vs the Exceptions tab — the
   stage 4 check found three different counts on one screen, so compare
   carefully; overtime waiting vs the overtime desk; closed days vs Close &
   send to payroll). Steps without access have no link and leak no counts the
   user may not see. Loads after the page: time it for 400 people × a week and
   a month; no error state leaves the page broken. Month view: where each
   step's click lands.
8. **Regression**: suites of `pb_attendance_flow`, `pb_clock`, `pb_time_hub`,
   `pb_close`, `pb_hr_workforce`, `pb_attendance_policy`, `pb_ess_workforce`,
   `pb_mission` on stage 5 code vs its parent commit; failures BY NAME. Upgrade
   a copy from the parent commit's code: no new errors.
9. **Chrome** at 1440, 1280 and 390 px, English and Vietnamese, HR officer:
   import a small file, see it on the Timeline, undo, see it gone; each
   refusal; the strip on every tab in every state; keyboard only (focus goes
   into and out of the confirm box properly); compare with the mock-up and say
   where it is noisier than "less chaos and less for the user to read".
   - **White-label rule (owner, standing): the word "Odoo" must never appear
     in anything a user can see.**
   - Times `07:30 AM`, dates `Mon 14 Dec`; contrast 4.5:1 / 3:1; no overflow;
     console errors. Delete screenshots and test files.

## Report

`STAGE5_CHECK.md`: verdict first (**ship** / **fix first**); findings most
serious first, each "blocks release" or "can follow later", with what you did,
what happened, what should happen, file:line, confidence; what you did NOT
check; test counts and differing names. No passwords.

Final message: verdict, findings in short form, not checked, DBs dropped.
