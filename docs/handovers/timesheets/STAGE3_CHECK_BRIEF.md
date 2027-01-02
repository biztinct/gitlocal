# TIMESHEETS stage 3 — independent check

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE3_CHECK.md`.

Worktree: `/Users/adity/Documents/GitHub/gitlocal-timesheets-s3` (branch
`timesheets-s3`, stage 3 UNCOMMITTED on origin/19.1). Do not touch any other
worktree. Local system `~/odoo19`; base DB `or8_walk`; kept walk DB
`ts_s3_walk` (copy it, do not change it). Your own DBs: `ts_s3c_*`, dropped at
the end.

Read first: `STAGE3_BRIEF.md` (what was ordered), `STAGE3_REPORT.md` and
`STAGE3_DETAIL.md` (the builder's claims — unproven until you prove them).

## Prove or break

1. **One zone rule (most important: it changes what clock time people see and
   could change hours).** Rule: the person's own zone → the company work
   schedule's zone → UTC. On a copy of the base DB compare origin/19.1 code and
   new code for every person-day in at least three months: shown clock times,
   the DAY a punch belongs to, hours totals per day and week, overtime, late /
   early flags, exceptions listed, and what pay reads (`pb_attendance_policy`
   clock payroll figures). The builder says only 7 person-days of one demo
   person change the shown time and no day or total moves — verify
   independently. Night shifts crossing midnight; a person with no zone; a
   company with no schedule zone; daylight-saving change days (Sydney).
   Builder note: "signing in from a browser in another zone can change a
   person's own zone" — find out exactly when that happens, whether stage 3
   makes it matter more (it now drives displayed times), and say how serious.
2. **One time format.** `07:30 AM` and `Mon 14 Dec` on: Timeline, day view,
   one-person view, Hours grid, Exceptions, approvals inbox, Import, Time
   clocks, Excel export (open the file and read the cells — real times or
   text? sortable?), portal Timesheet and Clock pages. Hunt for any remaining
   24-hour time, ISO date, US date, seconds, or UTC value on these screens.
   12:00 AM / 12:00 PM edge, midnight-crossing, Vietnamese language (AM/PM and
   day/month names — read the screens in Chrome in `vi_VN`, the builder did not).
   List the places the builder left in the old format and say which matter.
3. **Day view drawer.** Correct people and totals versus the Timeline cell it
   was opened from (sum check on several days); filters, search, day arrows,
   expanding a row to see raw clock in/out; one-person week; "Fix on
   Exceptions" lands somewhere useful; empty/loading/error states; a 400-person
   day (time it). Access: a line manager sees only their people; an employee
   cannot call the data method for others (try by RPC as employee, manager of
   another team, other company, portal user). Legal/private names or fields not
   leaked.
4. **Shared kits.** `pb_wf_kit` and `pb_filter_kit` changed: open at least six
   OTHER screens that use them (Time off, Overtime, Approvals inbox, People,
   Close & send to payroll, Leave calendar) and look for anything shifted,
   recoloured or broken. Console errors.
5. **Stage 1 leftovers**: contrast values as claimed (measure), "Raised by"
   line, "+N more" names.
6. **Regression.** Full suites of `pb_time_hub`, `pb_wf_kit`,
   `pb_attendance_flow`, `pb_hr_workforce`, `pb_clock`, `pb_ess_workforce`,
   `pb_filter_kit`, `pb_attendance_policy`, `pb_close`,
   `pb_me_attendance_review` on new code and on origin/19.1; compare failures
   BY NAME. The builder changed three older tests to the new format — check
   each change is honest (format only, not hiding a fault).
7. **Upgrade** a base copy from origin/19.1 code to the new code; no new errors.
8. **Chrome** on a copy of `ts_s3_walk` at 1440 px and 390 px, as HR officer,
   line manager and employee (portal pages). Keyboard only through the drawer.
   - **White-label rule (owner, standing): the word "Odoo" must never appear in
     anything a user can see.** Any occurrence is a finding.
   - Very easy English; no raw field names, JSON or HTML.
   - Contrast 4.5:1 normal, 3:1 large; visible focus; no overflow or clipping.
   - Delete every screenshot.

## Report

`STAGE3_CHECK.md`: verdict first (**ship** / **fix first**), findings most
serious first with what you did, what happened, what should happen, file:line
and confidence; "new fault" separate from "older behaviour"; what you did NOT
check; test counts by module before/after and differing test names.

Final message to me: verdict, findings in short form, not checked, DBs dropped.
