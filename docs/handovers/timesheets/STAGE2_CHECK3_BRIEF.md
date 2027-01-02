# TIMESHEETS stage 2 — third check (after fix round 2, the last round)

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE2_CHECK3.md`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc` (branch
`timesheets-s2`, stage 2 uncommitted on origin/19.1). Local system `~/odoo19`;
copy `ts_s2_walk` (do not change it); your DBs `ts_s2c3_*`, dropped at the end.
Other agents use DBs named `ts_s3*` — leave them alone.

Read: `STAGE2_CHECK2.md` (the findings), `STAGE2_FIX2_BRIEF.md` (what was
ordered, F1–F4), the "Fix round 2" section of `STAGE2_REPORT.md` (claims,
unproven).

## Prove or break — focus on what round 2 changed

1. **F3, the row identifier change (highest risk: it touches live stage 1
   code).** Every reader of the identifier: fix_times, undo_fix, withdraw_fix,
   day actions, bulk selection, focus move, JS keys, the manager's Attendance
   review page and Close & send to payroll if they share it. A person with two
   (and three) unworked shifts on one day: screen loads for HR and line manager;
   day off per shift; absent / leave clear all rows of the day with ONE record,
   undo restores all; fix times on one row. Old-format identifiers sent by a
   stale browser tab: refused cleanly, no crash, no wrong row acted on. A fix
   that was waiting for approval before the upgrade: still shown, still
   approvable and withdrawable after it.
2. **F1.** Leave-path company: manager step + HR step (enabled, saved, goes to
   HR, manager cannot approve); manager step only with self-approval forbidden
   (blocked, nothing saved — check the DB has no leave, no approval request, no
   mail); no-path company; officer filing (unchanged from before). Single row,
   bulk, and direct call agree. The prediction leaves nothing behind (no stray
   draft records, sequences aside).
3. **F2.** In English and `vi_VN`: no balance, overlap, kind not allowed, day
   sent to payroll, no access. No English fragments in Vietnamese sentences, no
   doubled words, dates match the row's format. An unexpected error still gives
   the general sentence and logs the real one.
4. **F4.** Each of the five small items as ordered.
5. **Pay re-check (short).** Paid public holiday worker (roster-only and weekly
   pattern): day off / absent / leave refused, pay figures identical; absent on
   an ordinary day changes no pay figure; undo exact.
6. **Access re-check (short)** for the three actions and the three leave lookup
   calls as employee, manager of another team, other-company user, portal user.
7. **Regression by name**: the eight suites (`pb_attendance_flow`,
   `pb_attendance_policy`, `pb_close`, `pb_time_hub`, `pb_timeoff`,
   `biz_approval_workflow`, `pb_me_attendance_review`, `pb_ess_workforce`) on the
   final code vs origin/19.1 — the same 18 old failures, nothing new.
8. **Upgrade** a base copy (`or8_walk`) from origin/19.1 to the new code for the
   five modules; no new errors.
9. **Chrome** at 1440 px as HR officer and line manager, English and Vietnamese,
   including a two-shift day and a leave-path company. Console clean.
   **White-label rule (owner, standing): the word "Odoo" must never appear in
   anything a user can see** — any occurrence is a finding. Delete screenshots.

## Report

`STAGE2_CHECK3.md`: verdict first (**ship** / **fix first**). This was the last
allowed fix round, so for each finding say plainly whether it must block the
release or can follow later. Findings most serious first with what you did,
what happened, what should happen, file:line, confidence. What you did NOT
check. Test counts and differing test names.

Final message to me: verdict, findings in short form with block / can-follow,
not checked, DBs dropped.
