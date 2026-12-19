# TIMESHEETS stage 2 — second independent check (after fix round 1)

You are an independent checker. Another agent started you: do your brief, do not
ask anyone to choose a route, do not start agents of your own. **Do not commit,
push, deploy or touch any server.** Do not fix product code: report. You may
write throwaway test scripts in your scratch area and you write ONE file:
`docs/handovers/timesheets/STAGE2_CHECK2.md`.

Worktree: `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc` (branch
`timesheets-s2`, stage 2 is UNCOMMITTED on top of origin/19.1 stage 1).
Local system: `~/odoo19`; base DB `or8_walk`; the kept walk DB is `ts_s2_walk`
(read STAGE2_REPORT.md "Fix round 1" for its logins and demo data). Create your
own DBs named `ts_s2c2_*` and drop them at the end. Never touch any other DB.

Read first, in this order: `STAGE2_BRIEF.md`, `STAGE2_CHECK.md` (first check),
`STAGE2_FIX_BRIEF.md` (what was ordered: A1, A2, B1–B6), `STAGE2_REPORT.md`
(the builder's claims; treat every claim as unproven), `RUNLOG.md`.

## What to prove or break

Do not trust the builder's tests; write your own attempts.

1. **Pay safety (most important).** `pb_attendance_policy/models/clock_payroll.py`
   and the day-off / absent / leave actions.
   - Paid public holiday with no clocks: roster-only worker AND weekly-pattern
     worker; day off, absent and convert-to-leave each attempted; paid days and
     paid hours identical before and after. Try by RPC directly, not only from
     the screen. Try bulk with a holiday row mixed among ordinary rows.
   - Unpaid / non-working holiday, a holiday in another company's calendar, a
     half-day holiday if the model has one: what happens, is it sensible?
   - Absent mark: no pay figure changes; only the "needs HR review" blocker goes.
     Check the fingerprint: a period with no marks must hash exactly as before
     this change (compare with origin/19.1 code on the same data).
   - Undo of each action restores the pay figures exactly.
   - Day already sent to payroll / locked: all three refused.
2. **A1 — officers' day off via the narrow elevated write.** Who can reach it:
   try as employee, line manager, HR officer, payroll manager, attendance
   administrator, a user of another company, portal user, and `env.su`. Own day
   refused. A shift of somebody outside the caller's companies refused. Can the
   item payload be bent to cancel a DIFFERENT shift (other person, other day,
   an already-worked shift, a shift id passed directly)? Is the audit trail
   truthful (real user named, not the superuser)?
3. **A2 — line manager converts to leave** (`pb_timeoff/models/report_request.py`,
   `_pb_apply_kinds_for`, `_pb_preview_request`, and the callers in
   `pb_attendance_flow/models/attendance_day_actions.py`).
   - Only a DIRECT report; not self; not a report's report; not a former report;
     not across companies; archived employee refused.
   - Nothing private is callable by RPC (confirm each new method name really is
     unreachable through `/web/dataset/call_kw` as a plain user).
   - `leave_kinds`, `leave_kinds_many`, `leave_preview`: can a manager or a plain
     employee use them to read another person's leave balances or kinds outside
     their people? Message for refusal must not reveal whether the person exists.
   - The created request: correct approver route, the manager cannot end up
     approving their own filing where the company's rule forbids it (the builder
     says the box refuses and saves nothing — prove it); `create_uid` is the
     manager; balance and overlap rules enforced under sudo; backdated days
     marked late and HR told.
   - Day must be a still-open "no clock-in or clock-out" exception: try an
     arbitrary date with no exception, a day with clock times, a future day.
4. **B2–B6**: convert-to-leave link hidden for HR/payroll managers without time
   off rights (and refused by RPC); plain sentences (no raw access text, no US
   date, no doubled words); bulk list and preselect; local-day hiding for a
   Sydney-zone worker and a night shift; undo refused after an approver acted;
   focus moves to the next row; one "Undo" label; lesson text true in English
   and Vietnamese.
5. **Regression.** Stage 1 flows (fix times, undo, withdraw, approval, own day
   waits) still work. Run the full suites of `pb_attendance_flow`,
   `pb_attendance_policy`, `pb_close`, `pb_time_hub`, `pb_timeoff`,
   `biz_approval_workflow`, `pb_me_attendance_review`, `pb_ess_workforce` on the
   NEW code and on plain `origin/19.1`, and compare failures BY NAME. Any test
   that fails only on the new code is a finding.
6. **Upgrade.** Upgrade a copy of the base DB from origin/19.1 code to the new
   code for the five changed modules; zero errors/warnings that are new.
7. **Screen check in Chrome** on `ts_s2_walk` at 1440 px and 390 px: Exceptions
   tab as HR officer, payroll manager, line manager, employee; single row and
   bulk; a public-holiday day; keyboard only. Read every visible string.
   - **White-label rule (owner, standing): the word "Odoo" must never appear in
     anything a user can see** (labels, errors, toasts, help, translations). Any
     occurrence is a finding. Technical identifiers in code are fine.
   - Plain, very easy English; no raw technical field names, JSON or HTML tags.
   - Contrast 4.5:1 normal text, 3:1 large; visible focus; no overflow.
   - Switch one user to Vietnamese and read the same rows (not done in check 1).
   - Console errors. Delete every screenshot you make.

## Report

`STAGE2_CHECK2.md`: verdict first — **ship** or **fix first**. Then findings,
most serious first, each with: what you did, what happened, what should happen,
file and line, and how sure you are. Separate "new fault" from "older behaviour
not from this work". List exactly what you did NOT check. Give before/after test
counts by module and the names of any differing tests.

Your final message to me: verdict, the findings list in short form, what was not
checked, DBs dropped/kept.
