# TIMEOFF2 P6 — overtime pay and timesheet holiday marks follow the person's own country

Owner ruling O9 (2026-12-09 22:40 Sydney): **yes** — overtime pay rates, the overtime week grid and the
timesheet "holiday" flag use only the holidays of the PERSON's own country of work, not every holiday of the
company. The owner must be shown who is affected before it goes live. Optional holidays: not now (O10).

Read first: `TIMEOFF2_LEDGER.md` (all rules; G3, G28–G44), `TIMEOFF2_P4_REPORT.md` section "Pay and attendance
readers" (the table and the T8 dump recipe — reuse it), `TIMEOFF2_FACTS.md` F24–F32.
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2`. No push, no release, no server.
P1–P4 are live (7d38a537e); P5 (395426f5a) is released separately — build on the current branch head.

## 0. Scope and binding non-goals

In scope — exactly three readers (do not re-derive; verify the lines, they may have shifted):
1. `pb_time_pay/models/time_pay.py:150-183` — overtime pay rates ("holiday rate" day).
2. `pb_time_pay/models/weekentry.py:22-33` — the overtime week grid's holiday set.
3. `pb_time_hub/models/time_hub.py:374-391` — timesheet review flags (reads through the week grid).
NOT in scope: clock payroll, formula payroll, standard payroll, leave counting (already by the person's own
calendar — untouched, proven by the T8 dump before/after); moving anyone to another calendar; optional
holidays; any holiday data change. The upgrade writes no holiday row, no leave, no overtime record, no payslip.

## 1. The rule (one helper, three callers)

One helper in pb_timeoff next to P4's country code (name it after P4's real helpers), e.g.
`_pb_holiday_dates_for(employees, date_from, date_to)` → `{employee_id: {date: name}}`:
a date is a holiday for a person when a global holiday row (`resource_id` empty, `time_type='leave'`) of
their company sits on THEIR working-hours calendar, or on no calendar, — the same rule stock leave counting
and clock payroll use (FACTS F20, F28). Batched: one read per distinct calendar, no per-person queries (R14).
People with no calendar: the company's default calendar. pb_time_pay / pb_time_hub call it only if the
method exists on the registry (no new manifest dependency unless one already exists — check and say which).
A company whose people all sit on one calendar must produce EXACTLY today's results (test).

## 2. History must not move

Overtime already approved, paid, or inside a pay run that is done keeps the rate it was given: the rule
applies to what is computed from now on. Find how each reader's result is stored (computed at entry, at
approval, at payslip?) and state it in the report. If a stored amount would be re-computed by the upgrade or
by a later routine recompute, guard it (records in a closed state are not re-rated) and prove it with a
before/after dump on a fixture with approved and paid holiday overtime.

## 3. "Who is affected" — a screen twin and a table for the owner

- Read-only method `pb.timeoff.overtime_holiday_impact(date_from, date_to)` (payroll manager gate): per
  company and country, the holiday dates that stop being a holiday for some people, how many people, and
  the overtime entries on those dates that are still open (not approved/paid) with their hours — these are
  the ones whose rate changes. No money figure for people without pay rights (O3).
- In the report: a ready-to-run READ-ONLY SQL (no writes) that produces the same table on a live database,
  so the architect can run it on the five databases before release.
- On screen: one calm line in the overtime week grid's header only when the signed-in person's own country
  differs from a holiday shown before — no new page. If there is no natural place, skip the line and say so.

## 4. Words, tests, report

No "Odoo", no customer names in any user-visible string; vi_VN + id_ID for new strings; versions bumped.
Install `pb_time_pay` / `pb_time_hub` on the local copy if absent (FACTS F10 command) — baseline first (G2).
- T1 one-calendar company: outputs of the three readers identical before/after (dump + `cmp`).
- T2 two-country company (VN default calendar + ID copy): a VN holiday is holiday-rate for the VN person,
  normal rate for the ID person; and the reverse; a holiday on no calendar is holiday-rate for both.
- T3 week grid offers holiday overtime only on the person's own holidays; a manager with staff in two
  countries sees each row by that row's person.
- T4 timesheet flag follows T3.
- T5 history: approved and paid holiday overtime on a now-foreign holiday keeps its rate and amount through
  the upgrade and through every recompute path you found.
- T6 untouched readers: P4's T8 dump identical before/after.
- T7 impact method: figures on a fixture; gate; no money without pay rights.
- T8 silent upgrade: no holiday row, leave, overtime entry, payslip or message changed by the upgrade.
- T9 foreign suites: pb_time_pay, pb_time_hub, pb_timesheet_approval, pb_attendance_policy, pb_timeoff,
  pb_ess_workforce (overtime page) + the known baseline compared by name.
- T10 browser: week grid for a VN and an ID person in one company; console clean; phone width.

Report `TIMEOFF2_P6_REPORT.md`: tests by name, how results are stored (§2), the impact SQL (§3),
deviations, not seen on screen, module list + versions for release, risk tier. Summary under 400 words.
