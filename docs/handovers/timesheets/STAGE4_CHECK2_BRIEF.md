# TIMESHEETS stage 4 — second independent check (after fix rounds 1 and 2, the last)

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE4_CHECK2.md`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-s4`, branch
`timesheets-s4`, rebased onto `origin/19.1` (stages 1–3 are live there):
`git diff origin/19.1` is all of stage 4. Local system `~/odoo19`; walk DB
`ts_s4_walk` (copy, never change; logins are described in `STAGE4_REPORT.md`);
your DBs `ts_s4c2_*`, dropped at the end. Other agents use `ts_s5*` — leave them.

**To avoid permission pop-ups that pause you while nobody can answer:** keep
shell commands simple. Write or edit scripts with the Write/Edit tools in your
own subfolder of `/private/tmp/claude-502/s/140109398410/scratchpad` and run
them with a short plain command — no long inline heredocs, no one-liners that
rewrite files, no chained `rm`.

Read: `STAGE4_CHECK.md` (first check), `STAGE4_FIX_BRIEF.md`, and "Fix round 1"
and "Fix round 2" in `STAGE4_REPORT.md` (claims, unproven).

## Prove or break

1. **One status, one count (was the blocker).** For the walk week and a
   400-person month: every cell's status on EVERY page of the grid == the day
   sheet's status == what Exceptions lists; the Excel Status column the same;
   "N to fix" from the new second call == sum over all cells == the Exceptions
   tab, under each filter (person, department, search, focus) and each "Show"
   choice; turning a page, changing filter or period never leaves a stale count
   (round 2 reuses the last answer — try to make it lie: change filter then
   page, change period quickly, two tabs). What the user sees while the count
   loads, and if the second call fails.
2. **Numbers unchanged.** Every hours figure in every cell and total equals the
   live code's (origin/19.1) figure for the same measure; Full report identical
   cell by cell to origin/19.1's in English and Vietnamese.
3. **Close & send to payroll** labels back to their own words and the lesson
   agrees; no "Overtime approved" claim there.
4. **Overall**: main number is clocked hours; overtime as a tag with no "+";
   clock times can be switched off; "Fix" chip opens Exceptions on that person
   and day (and the single-day filter stays cleared once cleared).
5. **Hours your way**: totals equal the sum of shown cells in both styles, on
   screen, day sheet and Excel; no "-0"; decimal comma follows the user's
   language.
6. **Portal "Request a fix"** night shift (10:00 PM → 06:00 AM "+1") saves the
   right UTC moments under the zone rule; a refusal saves nothing; tampered day
   → one plain sentence; own days only. Lock message date format. Draft badge
   contrast.
7. **Speed** on the same machine, origin/19.1 vs this code, 400 people: grid
   week and month, the count call, Download Excel; query counts. Is the ceiling
   test meaningful?
8. **Access by RPC** for every new or changed method (incl. the count call and
   the saved choices) as employee, line manager, other company's HR officer,
   portal user.
9. **Regression**: suites of `pb_time_hub`, `pb_hr_workforce`,
   `pb_attendance_flow`, `pb_close`, `pb_wf_kit`, `pb_ess_workforce`,
   `pb_attendance_policy`, `pb_mission`, `pb_me_portal` on this code vs
   origin/19.1; failures BY NAME (the builder says one extra failure,
   `TestP8Adversarial.test_ack_week_only_touches_my_own_shifts`, is a
   Sunday-date effect that also fails on the old code today — verify). Upgrade
   a copy from origin/19.1 code to this code: no new errors; time it.
10. **Chrome** at 1440, 1280 and 390 px, English and Vietnamese, HR officer +
    employee portal: every button combination, Overall with and without clock
    times, the switch, Fix chip, Excel downloads, keyboard only, empty / loading
    / error. Compare with the mock-up `docs/design/timesheets-redesign-poc.html`
    and judge "less chaos and less for the user to read".
    - **White-label rule (owner, standing): the word "Odoo" must never appear
      in anything a user can see** — screens, Excel cells, translations.
    - Times `07:30 AM`, dates `Mon 14 Dec`; contrast 4.5:1 / 3:1; visible
      focus; no overflow; console errors. Delete screenshots and downloads.

## Report

`STAGE4_CHECK2.md`: verdict first (**ship** / **fix first**). This was the last
allowed fix round: for each finding say "blocks release" or "can follow later".
Findings most serious first with what you did, what happened, what should
happen, file:line, confidence; what you did NOT check; test counts and
differing names. No passwords.

Final message: verdict, findings in short form, not checked, DBs dropped.
