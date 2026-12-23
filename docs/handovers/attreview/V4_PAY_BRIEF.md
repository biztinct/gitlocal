# ATTREVIEW V4-A — whole day off on a half-day leave kind pays a whole day; late-from-leave-end shown the same everywhere

Builder: Opus 5.5, high. You were started by another agent: do this brief, do not ask anyone to pick a route, do not
start agents. Do NOT commit, push, deploy, or touch any server. Work only in
`/Users/adity/Documents/GitHub/gitlocal-attreview3-pay` (branch `attreview-v3-pay`, reset to 4582f6ab7). Another
worker edits `pb_me_attendance_review` in a sibling folder: do not touch that module.
Keep logs in `/private/tmp/claude-502/s/599099632960/scratchpad/pay/`; delete only your own files. Ports 8491/8791
and databases named `attreview_d_*` only (other sessions run servers on this laptop; never touch `attreview_demo`).
Background: `docs/handovers/attreview/V3_PAY_BRIEF.md`, `V3_PAY_REPORT.md`, `V3_REPORT.md` (same folder as this file).

## Part 1 — the half-day pay fault (owner said: fix it, 23 Dec 2026)
Fact (do not work out again): `pb_attendance_policy/models/clock_payroll.py`, leave loop, `elif lv.request_unit_half:
share = 0.5`. A request on a leave kind that allows half days has `request_unit_half` true even when it covers the
whole day (am → pm) or several days, so a whole day off, not worked, pays 0.5 day instead of 1.
Live check 23 Dec (read-only): no approved request of this shape on rize, sudima, boustead, p0clone or the template;
4 on the demo site. So no real payslip moves, but write it as if some did.
Rule, per day of the request: 0.5 only when that day is really half — the request's first day with
`request_date_from_period == 'pm'`, or its last day with `request_date_to_period == 'am'`, or a one-day request with
both periods equal ('am'/'am' or 'pm'/'pm'). Every other day of the request is a whole day (share 1.0). A one-day
'pm' → 'am' request is invalid data: treat as 0.5 and do not crash. Apply the same per-day rule wherever V3-D uses the
half-day share (the part-day-on-a-worked-day path, the whole-day clash test — keep using `_pb_leave_covers` there —
and anything else in the module that hard-codes 0.5 for `request_unit_half`; grep for it and list every place in
your report, also in other modules such as `pb_time_pay`, `pb_timeoff`, `pb_attendance_flow`,
`application_payroll_source.py`; fix those outside `pb_attendance_policy` only if the same fault is plain and the
fix is one line, otherwise report them).
`signature()` must change for an affected person/period so an already computed payslip is flagged as stale (the
first checker noted signatures would not flag it): add the per-day shares of approved half-day-kind requests to the
fingerprint ONLY when at least one day's share differs from 0.5 (so every other fingerprint stays as it was).

## Part 2 — "late from the end of leave" must read the same everywhere
V3-D made the day's stored result count lateness from the end of approved leave (`leave_start` in the result). The
V3-D builder reported that `pb_time_pay` and HR's exception list (`pb_attendance_flow/models/attendance_exception.py`
~220–232, 319–333) "ignore lateness after part-day leave". Find out exactly what each shows for: shift 08:00,
approved morning leave, afternoon starts 13:00, clock-in 13:20 (stored result: late 20). Expected everywhere a
person can see or pay uses lateness: 20 minutes late, the band's deduction for 20 minutes. For each place state:
what it shows now, where the number comes from (stored result or its own arithmetic), and fix it to follow the
stored result / the same rule. If a place computes lateness itself from the shift start, make it read the stored
result's value instead (do not copy the rule a third time). Keep closed periods untouched.
User-visible text: very easy English; translations as the module already does; **the word "Odoo" must never appear
in anything a user can see**. No customer names.

## Files
In scope: `pb_attendance_policy/models/clock_payroll.py` (+ tests), and for Part 2 the smallest set of files in
`pb_time_pay` and `pb_attendance_flow` that need it (+ tests). Not in scope: `engine.py`, `day_evidence.py`,
`pb_me_attendance_review`, any `__manifest__.py` version, `docs/deploy/PENDING.md`.

## Checks (number them, real output lines)
1. `py_compile`.
2. New tests with exact numbers: whole day am→pm on a half-day kind, not worked → 1.0 (paid kind), 0 (unpaid);
   real half day → 0.5; three-day request pm-start … am-end → 0.5 + 1 + 0.5; one-day am/am → 0.5; whole day + clock
   records → still the `leave_worked` stop; signature changes for the am→pm case and is unchanged for a real half day;
   people on day-unit kinds unchanged. Part 2: the 13:20 case in each place you touched.
3. Full suite before/after on a fresh database (drop after):
   `export PATH=/opt/homebrew/opt/postgresql@16/bin:$PATH; createdb -h localhost -U odoo -O odoo attreview_d_test &&
   cd /Users/adity/odoo19 && ./venv/bin/python odoo/odoo-bin -c odoo-local.conf
   --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview3-pay
   -d attreview_d_test -i pb_attendance_policy,pb_timeoff,pb_me_attendance_review,pb_attendance_flow,pb_time_pay
   --test-enable --test-tags /pb_attendance_policy,/pb_me_attendance_review,/pb_attendance_flow,/pb_time_pay
   --stop-after-init --log-level=test --http-port=8491 --gevent-port=8791 > <log> 2>&1`
   Known old failures: TestAttendanceFlow 07 and 08. Get the "before" line for `/pb_time_pay` from the base commit
   (`git archive 4582f6ab7` into your scratch folder).
4. `git diff --stat`; grep no "Odoo" in added user-visible strings.

## Report (350 words or fewer)
Part 1: what changed, every 0.5 place found. Part 2: per place — shows now / source / fixed or not and why. Real
results of checks 1–4, what you could not verify. Detail in `docs/handovers/attreview/V4_PAY_REPORT.md`.
