# TIMESHEETS stage 4 — independent check

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE4_CHECK.md`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-s4`, branch
`timesheets-s4`: one commit "TIMESHEETS S4…" on top of stage 3's commit
(`git diff HEAD~1` is stage 4). Local system `~/odoo19`; walk DB `ts_s4_walk`
(copy it, never change it; logins and demo cases are in `STAGE4_REPORT.md`);
your DBs `ts_s4c_*`, dropped at the end.

**To avoid permission pop-ups that pause you while the owner is away:** keep
shell commands simple. Write or edit scripts with the Write/Edit tools in your
own subfolder of `/private/tmp/claude-502/s/140109398410/scratchpad` and run
them with a short plain command — no long inline heredocs, no one-liners that
rewrite files, no chained `rm`.

Read: `STAGE4_BRIEF.md` (what was ordered, the owner's rules), `STAGE4_REPORT.md`
(claims, unproven), and open the mock-up `docs/design/timesheets-redesign-poc.html`
(Hours grid screen) in Chrome to compare.

## Prove or break

1. **Numbers are right.** For every demo case and a 400-person month: each
   cell's figures for each measure equal what the stage 3 code showed for the
   same measure (compare by RPC, old vs new); totals row/column add up; Overall
   cell hours, "+N" overtime, bar split and status agree with the single
   measures; leave / day off / absent / public holiday tags agree with the
   Exceptions tab and the day sheet. The builder notes "Normal hours" is clocked
   time so a cell can read "14.17 +5" — describe exactly what each number is
   and whether a reader could add them up wrongly.
2. **Hours your way.** `8.5` vs `8 h 30 min` on every figure of Timeline, Hours
   grid, totals, day sheet and Excel; rounding (7.99, 0.01, 23.999, negative or
   zero, totals of rounded cells vs rounded total); Vietnamese style; the
   choice is per user and survives reload; one user's choice never changes
   another's.
3. **Excel matches the screen.** Download with several button/filter/period/
   language/hours-style combinations and read the cells against the screen:
   same people, order, names, figures; times real time cells, dates real dates;
   no formula injection from a name starting with `=` `+` `-` `@`; "Full
   report" is byte-for-byte the old nine-sheet workbook on the same data
   (compare with stage 3 code).
4. **Easier names.** Grep for every old name (Recorded OT, Approved OT,
   Estimated excess, Approved bonus, Night premium, Regular hours where
   replaced) in strings and translations of the Timesheets screens, lessons and
   Excel; list any left and say whether a user can see it. The three renamed
   labels on Close & send to payroll: do they still mean the same figures?
   `pb_mission` changed — why, and is it safe?
5. **Clock times and Edited mark**: first in / last out with several punches,
   night shift `+1`, missing in/out, zone rule from stage 3 respected.
6. **Fix on Exceptions** single day: lands on that person and day; the chip
   clears; works for a day with stage 2 actions.
7. **Access by RPC**: every new method as employee, line manager, other
   company's HR officer, portal user; user-settings writes cannot be used to
   write other users' settings or other fields.
8. **Speed**: 400 people × a month, server time and query count old vs new;
   say if the added cost is acceptable; Download Excel time.
9. **Regression**: suites of `pb_time_hub`, `pb_hr_workforce`,
   `pb_attendance_flow`, `pb_close`, `pb_wf_kit`, `pb_ess_workforce`,
   `pb_attendance_policy`, `pb_mission` on stage 4 code vs its parent commit;
   failures BY NAME; anything failing only on new code is a finding. Upgrade a
   copy from the parent commit's code to stage 4: no new errors.
10. **Chrome** at 1440, 1280 and 390 px, English and Vietnamese, HR officer:
    every button combination, Overall, the switch, keyboard only, empty,
    loading, error. Compare with the mock-up and say where it falls short of a
    premium, calm screen ("less chaos and less for the user to read").
    - **White-label rule (owner, standing): the word "Odoo" must never appear
      in anything a user can see** — screens, Excel cells, translations.
    - Contrast 4.5:1 / 3:1; visible focus; no overflow. Console errors.
    - Delete screenshots and downloaded files.

## Report

`STAGE4_CHECK.md`: verdict first (**ship** / **fix first**); findings most
serious first, each "blocks release" or "can follow later", with what you did,
what happened, what should happen, file:line, confidence; what you did NOT
check; test counts and differing names.

Final message: verdict, findings in short form, not checked, DBs dropped.
