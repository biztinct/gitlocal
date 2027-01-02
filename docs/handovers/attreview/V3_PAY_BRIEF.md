# ATTREVIEW V3-D — part-day leave: pay the worked part plus the leave part; lateness counts from the end of leave

Builder: Opus 5.5, high. You were started by another agent: do this brief, do not ask anyone to pick a route, do not
start agents of your own. Do NOT commit, push, deploy, or touch any server. Work only in
`/Users/adity/Documents/GitHub/gitlocal-attreview3-pay` (branch `attreview-v3-pay`). Two other workers have
uncommitted work in sibling folders (`gitlocal-attreview3-leave`: part-day leave on the review screen;
`gitlocal-attreview3-speed`: sheet speed, including batching in `pb_attendance_policy/models/day_evidence.py`).
Do not edit `day_evidence.py` or anything in `pb_me_attendance_review`.

Background and evidence: `/Users/adity/Documents/GitHub/gitlocal-attreview3-leave/docs/handovers/attreview/V3_LEAVE_REPORT.md`
sections 1, 2 and 5 (read-only).

## 1. Owner decisions (22 Dec 2026)
D1. A day with approved PART-day leave (half day, or hours shorter than the shift) and clock records pays the worked
    part plus the leave part. It must no longer blank the person's clock pay figures for the period.
D2. With approved leave over the start of the shift, lateness counts from the end of the leave, not from the shift
    start. Example: shift 08:00, approved morning leave, clock-in 13:00 → not late if the afternoon starts at 13:00.

## 2. Verified facts (do not work these out again)
- `pb_attendance_policy/models/clock_payroll.py` (569 lines), per-employee loop from ~259: `worked_days +=
  normal / planned` (~290, so a half day worked already counts as about 0.5), `worked_dates` (297, 307, 310),
  `late_dates` (~295). Leave loop ~360–388: not validated → blocker `leave_pending`; unknown fraction → `leave_type`;
  for each due day not a holiday: `if day in worked_dates: blockers['leave_worked'].add(day)`, elif hours →
  `leave_days += number_of_hours / planned * fraction`, elif half → `0.5 * fraction`, else `fraction`.
  Any blocker turns EVERY fact of the person into `conflict` with no value (~453–455). Allowance loop ~395–420 uses
  `approved_leave_dates`, `late_dates`, `actual_absence`. `signature()` ~459 fingerprints what the facts read.
- `pb_attendance_policy/models/policy.py` ~340–392 builds the inputs and calls `engine.calculate(points, start,
  boundary, end, breaks, bands, category, day_kind, night_intervals)`. An existing "approved afternoon" work
  arrangement already moves the start: `_approved_afternoon()` (`work_rules.py:499`), `_afternoon_start(start,
  boundary, breaks)` (`work_rules.py:504`), used at policy.py 379–389, work_rules.py 568–582 and 753–755 (result key
  `afternoon_start`).
- `pb_attendance_policy/engine.py`: pure function, `late = max(0, first - start)`; no leave input. Leave it pure.
- `pb_attendance_policy/models/day_evidence.py:53–117`: `_pb_excused_dates` / `_pb_leave_covers` decide when approved
  leave clears a whole day (unchanged; reuse `_pb_leave_covers` to tell part-day from whole-day, read-only).
- `pb_attendance_flow/models/attendance_exception.py:220–232, 319–333` already hides late / left-early lines that
  fall inside approved part-day leave (an example of reading the leave window).
- hr.leave fields: `request_unit_half`, `request_date_from_period` ('am'/'pm'), `request_unit_hours`,
  `request_hour_from/to` (floats, employee's time zone), `number_of_hours`.
- Tests live in `pb_attendance_policy/tests/` (`test_clock_payroll.py`, `test_policy.py`, `test_work_rules.py`,
  `test_work_recalculation.py`, `test_zone_rule.py`).

## 3. Design
3.1 Pay facts (`clock_payroll.py`)
- Whole-day approved leave on a day with clock records: unchanged, still the `leave_worked` blocker (a true clash).
  "Whole day" = `_pb_leave_covers` says the request covers the day (full-day request, or hours over the whole shift).
- PART-day approved leave on a worked day: no blocker. Leave share of the day = 0.5 for a half day, or
  `number_of_hours / planned` for hours (same `planned` logic as the existing hours branch). Add
  `leave_share * fraction` to `leave_days`, but never let the day pay more than one day: cap the leave share at
  `1 - worked share of that day` (keep the per-day worked share while the shifts loop runs; floor at 0).
  Two part requests on one day: sum, same cap.
- PART-day approved leave on a day NOT worked: unchanged (0.5 / hours share).
- Waiting leave (`leave_pending`) and unknown leave type (`leave_type`): unchanged.
- Allowance loop: a day with approved part-day leave is not an absence (already true through
  `approved_leave_dates`); lateness on it follows 3.2.
- Keep `signature()` truthful: it must change when a leave's part/hours change, if it does not already.
3.2 Lateness (`policy.py`, `work_rules.py`)
- When the day's roster row has approved (`validate`) part-day leave whose window starts at or before the shift
  start (morning half day, or hours from the shift start), move `start` to the end of the leave window before
  calling `calculate`: for a morning half day use the same `_afternoon_start(start, boundary, breaks)` the approved
  afternoon uses; for hours use `request_hour_to` on that date in the employee's time zone (follow the zone rule in
  `test_zone_rule.py` / the existing helpers; do not invent a new conversion). Never move the start earlier, never
  past the shift end. Record it in the result (`leave_start` ISO) so screens can explain it. If both an approved
  afternoon arrangement and morning leave exist, the later start wins.
- Leave at the END of the shift (afternoon half day, hours to the shift end) changes nothing in lateness; the
  shorter worked hours are covered by the leave share in 3.1. Check that no "left early" penalty exists in the
  engine path (the first builder found none) and say so.
- Only approved leave moves the start; waiting leave does not.
- Unlike the approved-afternoon branch, a clock-in BEFORE the leave end is not an error: the person simply is not
  late (late = 0), and time worked before the leave end still counts as worked (pass the original start as the
  earliest counted time if the engine needs it; do not lose worked hours). Think this through and test it.
3.3 Recalculation
- When a part-day leave becomes approved, is refused or cancelled after the day was already calculated, the day
  must be recalculated the way other late changes are (see `pb.work.recalculation`, `test_work_recalculation.py`,
  and how a full-day leave approval already triggers it — the Phase 2 work in `day_evidence.py`/`hr.leave` hooks).
  Frozen and locked periods stay untouched, exactly as today.
3.4 Wording: any new user-visible label, error or help text is very easy English; **the word "Odoo" must never
  appear in anything a user can see**. If you add text shown on portal pages give it a Vietnamese translation the
  way the module already does. No customer names; demo names only.

## 4. Files
In scope: `pb_attendance_policy/models/clock_payroll.py`, `policy.py`, `work_rules.py`, the hr.leave hook file if
recalculation needs it, tests under `pb_attendance_policy/tests/` (new file `test_part_day_leave.py` + import).
Do NOT touch: `engine.py` signature (keep it pure; a new optional argument is acceptable only if 3.2 truly needs
it, with standalone tests), `day_evidence.py`, `pb_me_attendance_review`, `pb_timeoff`, any `__manifest__.py`
version (the orchestrator bumps it), `docs/deploy/PENDING.md`.

## 5. Checks (number them in your report, with real output lines)
1. `python3 -m py_compile` on changed files.
2. New tests, each with exact expected numbers:
   a. morning worked 4 h of an 8 h shift + approved afternoon half day, paid kind (fraction 1): no blocker,
      worked_days ≈ 0.5, paid_leave_days 0.5, paid_days 1.0;
   b. same with an unpaid kind (fraction 0): paid_days ≈ 0.5;
   c. full shift worked + approved half day: paid_days capped at 1.0, no blocker;
   d. hours leave 2 h of 8 h + 6 h worked: paid_days 1.0;
   e. whole-day leave + clock records: `leave_worked` blocker still raised;
   f. waiting part-day leave: `leave_pending` still raised;
   g. approved morning half day, clock-in at the afternoon start: late 0, no deduction; clock-in 20 min after the
      afternoon start: late 20 and the matching band's deduction;
   h. hours leave 08:00–10:00, clock-in 10:05: late 5; clock-in 09:30: late 0 and the 09:30–10:00 time still counted;
   i. waiting morning leave: lateness unchanged (from shift start);
   j. leave approved AFTER the day was calculated → the day's stored result is recalculated; frozen period is not;
   k. two employees in one `facts_many` call: one person's part-day leave does not change the other's figures.
3. The whole existing suite of the module still passes. Fresh throwaway database, then drop it:
   `export PATH=/opt/homebrew/opt/postgresql@16/bin:$PATH; dropdb -h localhost -U odoo --if-exists attreview_d_test &&
   createdb -h localhost -U odoo -O odoo attreview_d_test && cd /Users/adity/odoo19 && ./venv/bin/python
   odoo/odoo-bin -c odoo-local.conf
   --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview3-pay
   -d attreview_d_test -i pb_attendance_policy --test-enable --test-tags /pb_attendance_policy --stop-after-init
   --log-level=test --http-port=8491 --gevent-port=8791 > <scratch log> 2>&1` (ports 8491/8791 only; never touch
   databases named `attreview_demo`, `attreview_c_*`, `attreview_b*`). Run the same suite on the UNCHANGED code
   first (sibling folder `/Users/adity/Documents/GitHub/gitlocal-attreview2`, read-only, as the addons path) so old
   failures are told apart from new ones; report both result lines.
4. Also run the tests of modules that read these results and are installed with them, if they exist locally:
   `/pb_attendance_flow`, `/pb_me_attendance_review`, `/pb_time_hub` — before and after, result lines only.
5. `git diff --stat` shows only in-scope files. grep: no "Odoo" in any user-visible string you added.

## 6. Report (400 words or fewer)
What changed per 3.1–3.3, real results of checks 1–5 (before and after lines), every place you found that still
treats part-day leave wrongly but is out of scope, what you could not verify, any owner decision. Long detail in
`docs/handovers/attreview/V3_PAY_REPORT.md` in your folder.
