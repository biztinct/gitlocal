# ATTREVIEW V6-A — month view under 2 s on a 680-person site: store each day's result

Worker brief. You build and test; you do NOT commit, push, deploy, ssh, or start agents. Report ≤400 words,
also saved as `V6_SPEED_REPORT.md` in this folder.
Worktree `/Users/adity/Documents/GitHub/gitlocal-attreview6` (branch `attreview-v6`).
Read first: `V3_SPEED_REPORT.md`, `V5_SPEED_BRIEF.md`, `V5_SPEED_REPORT.md`, `V3_REPORT.md` (section V5).

## Where we are
Portal screen `/my/team/attendance`, op `timesheets` (`pb_me_attendance_review/sheet.py` `_handle` →
`_team_sheet`, light answer for periods > 7 days since V5). Live, 679 people × 1 month = 13,638 days:
request 2.9–3.0 s warm, 4.1 s first call after a restart; week (3,505 days, full rows) 2.7 s. Payload is fine now
(1.3 MB). What is left is server work per day on every call: reading clock records (`_pb_day_punches` in
`pb_attendance_policy/models/day_evidence.py`), flags/leave/overtime/confirmations, building state + version.
V5 added an in-process memory of parsed days keyed by database + roster row + (xmin, ctid) versions; it is
per worker and empty after every restart.

## Goal
**Month ≤ 1.5 s and week ≤ 1.2 s server time, warm AND on the first call after a restart, for ~680 staff on the
local copy**, with answers identical to today's.

## Approach
Profile first and say where the time goes. Then make the per-day work happen once, not on every call:
a stored summary of each day (a small table or stored fields) written when its inputs change, or validated on
read by a cheap version key the way the V5 memory is. You choose; hard rules:
- A stored value is NEVER trusted blind. Either every input that can change the answer invalidates it in the
  same transaction, or it is checked on read against a version key covering every input (roster row, its
  attendance, clock records, corrections and their steps, overtime decisions, confirmations, approved/pending
  leave, holidays, policy and shift rules, work arrangements, time zone, day closed/locked). List the inputs
  and how each is covered. If one cannot be covered cheaply, keep that part computed live.
- What depends on WHO is looking (scope, `mine`, own-entry rules) or on "now" is never stored.
- Same answers: for day, week and month, admin and team manager, the JSON is byte-identical to the code on
  `origin/19.1` — including after edits made between two calls (attack list below).
- Multi-database server, several worker processes, six tenants: no cross-database leak, bounded memory,
  safe under concurrent writes (no lost invalidation, no deadlock with the hr.leave hook in
  `leave_recalculation.py` or the roster `FOR UPDATE` in confirm_days).
- A module upgrade must leave things correct with no manual step (empty store fills itself lazily or in a
  bounded post-init; an upgrade must not take minutes on 400,000 roster rows).
- No change of rules, pay facts, `signature()`, or stored calculations. Do not edit `work_rules.py`,
  `policy.py` rule logic, `engine.py`, `clock_payroll.py`, `pb_time_pay`, `pb_ess_workforce`, `pb_me_team`
  (another worker is there). `day_evidence.py` and `sheet.py`/`review.py`/`review.js` are yours.
- White-label rule: the word "Odoo" must never appear in any user-visible string. Easy English; new screen
  strings need en/vi/id. No passwords, customer names or data anywhere.
- Bump versions and the `review.js` cache key if you touch them (pb_me_attendance_review 19.0.1.6.0 → 1.7.0;
  pb_attendance_policy 19.0.1.8.0 → 1.9.0 if changed).

## Attack list for the sameness proof (each: call, change, call; compare with fresh code on a twin database)
clock record added/removed/moved to another day; correction saved, sent back, approved, reopened; day
confirmed and undone; overtime decided; leave requested, approved, refused, cancelled, deleted (whole, half,
hourly, after midnight on a night shift); public holiday added; shift moved, swapped, deleted, published;
policy grace/bands changed; employee moved team or archived; week approved / day locked; change by another
connection while the first holds a transaction; restart between calls.

## Test set-up (local only)
`/Users/adity/odoo19`, `./venv/bin/python odoo/odoo-bin -c odoo-local.conf --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview6`,
port 8181. The old demo database is gone: seed your own (~680 staff, a month, variety as in V3_SPEED_REPORT).
Databases named `attreview6a_*` only; drop them and stop servers at the end. Scratch folder (yours only):
`/private/tmp/claude-502/s/599099632960/scratchpad/v6speed`. Prefix long runs with `caffeinate -i`.

## Measure of done
1. Profile before/after; timings table (day/week/month × 150 and 680 staff × warm and first-call-after-restart,
   median of 5), bytes unchanged.
2. Sameness proof incl. the attack list, with counts.
3. Tests added (invalidations, scope, query counts); module tests on a fresh database with counts (known base
   failure: `TestPortalReview.test_unplanned_day_review_and_scope`).
4. Upgrade time on your 680-staff copy.
5. Chrome 1440 and 390 px on the 680-staff month: counters, search, calendar, list, drawer open/save, confirm +
   undo; console clean; screenshots removed.
6. What you did not check; anything left.
