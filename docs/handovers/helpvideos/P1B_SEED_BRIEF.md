# P1B brief: the practice company seed

You are a worker for the HELPVIDEOS programme. Read `docs/handovers/helpvideos/HELPVIDEOS_PROGRAM.md`
(rules R2, R9, R10) and all of `docs/handovers/helpvideos/HELPVIDEOS_FACTS.md` first. Do this brief, do not
start other agents, do not commit, push, deploy or install packages. Work only inside this worktree.

## Goal

One script, `tools/help-video/seed/seed.py`, that builds the practice company and people of FACTS F-PEOPLE
in a local database so that the employee pages under `/my` show the baseline described there. The
orchestrator runs it; you cannot reach the database from your sandbox.

## How it is run (fixed)

`HV_PASSWORD=... ~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin shell -c ~/odoo19/odoo-local.conf
--addons-path=... -d hv_demo --no-http < tools/help-video/seed/seed.py`

So the script runs inside the Odoo shell with `env` defined. It must end with `env.cr.commit()` and print one
final line `HV SEED OK` followed by a JSON summary (ids of the company, the four people, the leave types, the
payslips, counts of shifts and attendances, the missing day, the date used as today). On any error it must
roll back, print `HV SEED FAILED: <reason>` and raise, so the exit code is not 0.

## Requirements

1. **Idempotent and date-rebased.** A second run on the same day changes nothing. A run on a later day moves
   the shifts, attendances and the "missing" day to match the new today, without duplicates. Find existing
   records by stable keys (company name, logins, an `HV` marker in a note/reference field where the model has one),
   never by id.
2. **Company** "DEMO Sunrise Trading": country Vietnam, currency VND, a working calendar Monday-Friday 08:00-17:00
   with a one-hour lunch, time zone `Asia/Ho_Chi_Minh`. Add it to nothing else: existing companies are not changed.
3. **People and logins** exactly as F-PEOPLE (names, logins, kinds of login, who reports to whom, same department
   "Sales"). Employees get `work_email` = login where there is one, a job title, the company, the calendar, the
   time zone and (where the field exists) the country of work Vietnam. Portal logins hold `base.group_portal` only
   (see F-USERS); Hoa is an internal user with the time off officer and HR officer groups, company-restricted to
   the practice company. All three logins get `HV_PASSWORD`, language `en_US`, time zone `Asia/Ho_Chi_Minh`.
   When `HV_PASSWORD` is empty or missing, fail (do not invent a password, do not write one in the file).
4. **Website languages:** make sure `vi_VN` and `id_ID` are active and in `language_ids` of every website
   (F-LANG). Do not change the default language.
5. **Leave** (F-LEAVE): two leave types for this company only, "Annual leave" (days, needs allocation, approved by
   the manager) and "Sick leave" (days, needs allocation, approved by the manager); validated allocations
   12 and 30 days for Lan for the current year (and 12 for Mai and Minh); one validated 3-day annual leave for Lan
   about two months before today on working days, so 9 days are available; one validated 2-day annual leave for
   Mai on working days about three weeks after today (so "who is away" has a row). Lay the approval route for the new
   company with `env['hr.leave']._approval_seed_default(company)` and check that an active `biz.approval.binding`
   for the leave process exists afterwards; fail with a clear message if not. Seeded leaves must end in state
   `validate` through the model's own methods where possible; if you must write a state directly, say where and
   why in a comment and in the report.
6. **Pay** (F-PAY): an open `hr.contract` for Lan at 18,000,000 VND per month; three payslips in state `done` for
   the last three whole months with exactly the lines and amounts of F-PEOPLE, a Net line that `pb_net_line()`
   finds, `pb_pay_hold` false where the field exists. Do not run the payroll engine: create the payslips and
   their lines directly (study `docs/handovers/mehome/m2_walk_seed.py` for a way that worked, including what it had
   to force). The payslip name / number should read naturally (for example "Salary slip, November 2026").
7. **Time** (F-TIME): published `hr.shift.planning` rows 08:00-17:00 local time, Monday to Friday, for last week,
   this week and next week for Lan (next week's not confirmed; earlier ones confirmed where the model allows);
   `hr.attendance` 08:00-17:00 local for every past working day of last week and this week except the last working
   day before today, which keeps its shift and has no attendance. No open attendance, nothing dated in the future.
   Times are stored in UTC: convert from `Asia/Ho_Chi_Minh`. Leave the portal clock switch at its default (on).
8. **Self-check at the end of the script**, before the commit, using the same model methods the pages use, run as
   Lan's user where the method depends on the user (`env(user=lan_user)`): `get_my_leave` shows Annual leave with
   9 available; the payslip domain of the portal controller finds three payslips and `pb_net_line()` gives
   16,718,500 on each; the timesheet week data for the week of the missing day flags that day as `missing` and no
   day as `open`; next week's shifts are published and unconfirmed. Any mismatch fails the run with the expected
   and the found value.
9. **No real data.** Invented names only (those in F-PEOPLE). Nothing is copied from other companies in the
   database. No customer names, no e-mail domains other than `sunrise.example`.

## Scope

- Files in scope: `tools/help-video/seed/**` only (create `seed.py`, and `README.md` of at most 30 lines).
- Do not touch product modules, the recorder files in `tools/help-video/*.js`, `docs/`, or `.gitignore`.
- Out of scope: resetting between recordings (the orchestrator restores a database snapshot), the recorder,
  other people or scenarios, overtime, expenses, documents.

## Checks to run yourself (numbered; report each)

1. `python3 -m py_compile tools/help-video/seed/seed.py`.
2. For every model and field name the script uses, show that it exists in this repo or in stock Odoo 19 by citing
   file and line (stock source is at `~/odoo19/odoo/addons` and `~/odoo19/odoo/odoo/addons` if readable; say
   "stock, not readable" otherwise). List any name you could not confirm.
3. The arithmetic: the payslip lines sum to the Net of F-PEOPLE; the leave numbers give 9.
4. `grep -n -i "password\|passwd" tools/help-video/seed/seed.py` shows only reads of `HV_PASSWORD`.

## Report (at most 300 words, to the report file)

What the script creates, the result of checks 1-4, every place it forces a state or bypasses a model method
and why, every name you could not confirm, and anything open.
