# TIMEOFF2 P4 — holidays by Country of Work, the "Holiday calendar" tab, and the on-screen catch-up

Read first: `TIMEOFF2_LEDGER.md` (all rules, rulings O1, A8, gotcha **G3** above all), the P1–P3 reports,
then `TIMEOFF2_FACTS.md` section D in full (F24–F32; do not re-derive) and gaps L7–L9, then the mock-up
`docs/design/time-off-poc.html` (function `holidays`, `holRow`, CSS `.yr`, `.mm`, `.hl`, `.k-*`).
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2`. No push, no release, no server.

**This is the risky phase.** Any create/write/unlink of a holiday row makes stock re-count every open or
approved leave of that company over those dates, can refuse leave and sends notices (F25, G3). Therefore:
**the module upgrade must not create, change or delete a single holiday row, and must not change a single
`hr.leave`.** Test T1 proves it. Data only changes when an officer presses a button after a preview.

## Live facts (read-only counts taken 2026-12-09 14:50 Sydney; do not re-query the server)

- rize: one company; its people already sit on four per-country working-hours calendars (copies of the
  company calendar: Vietnam 70, India 30, Singapore 2, Indonesia 137; 4 people with no Country of Work on the
  company calendar). **No holiday exists on any calendar from 2026 on.** 8 open/approved leave requests from 2026.
- sudima: one company, one calendar, 678 people all Vietnam, 20 holidays from 2026, no leave.
- payobook (demo): main company 4,545 people on one Vietnam calendar with 11 holidays; 1 person on a
  Singapore copy that already has the same 11.
So on live the country calendars already exist and almost nothing needs catching up; what is missing is the
WRITERS putting a holiday on the right country's calendars, and screens that think in countries.

## 0. Scope and binding non-goals

In scope: (A) country on calendars, holiday rows and batches; (B) writers by country; (C) display readers by
country; (D) optional holidays; (E) the catch-up review (screen twin of a data sync); (F) the Holiday
calendar tab + "Next holidays" card; (G) words, lessons, tests.
NOT in scope and NOT to be changed: stock counting; any reader that affects PAY or attendance outcomes —
`pb_time_pay/models/time_pay.py:150-183`, `pb_time_pay/models/weekentry.py:22-33`,
`pb_time_hub/models/time_hub.py:374-391`, clock payroll, formula payroll, om payroll (F28). For those,
write a table in the report: what each reads today, what would change if it read by the person's calendar,
and who would be affected — the owner decides later. Do not move any employee to another calendar (F30.6).
Collective leave is display only (L9). No new countries in the Country of Work list (ruling A6).

Hero moment: the whole year of one country on one screen, and next to it the plain sentence that tells HR
exactly which holidays some of their people are missing — with a preview of what fixing it changes.

## 1. Part A — country on the data (ruling A8, design B in F32)

- `resource.calendar.pb_country_id` (Many2one res.country, stored, indexed). Set by: `_pb_in_work_timezone`
  when it creates a copy for a `payroll_country` (`pb_hr_payroll_formula/models/employee_work_timezone.py:
  32-81,126-147` — the field itself lives in pb_timeoff; pb_hr_payroll_formula sets it only `if` the field
  exists, no new dependency in either direction; say in the report how you wired it); company default
  calendar = company country. **Backfill at upgrade** (post-migration, plain SQL or `_write`, never touching
  holiday rows): a calendar's country = the single most common P1 `pb_leave_country_id` of the active people
  on it; if nobody is on it: the country implied by its timezone for copies (`COUNTRY_TIMEZONES` reversed),
  else the company's country. Idempotent; logs one line per calendar.
- `resource.calendar.leaves.pb_country_id` = stored related of its calendar's country (rows with no
  calendar: the company's country). Adding it must not go through `write()` on the rows (G3) — prove in T1.
- `pb.holiday.batch.country_id` (default company country; existing rows filled by SQL — published batches
  are immutable through the ORM, F26).
- Officers can correct a calendar's country on screen (backend-needs-a-screen-twin rule): in the Holiday
  calendar tab, a small "Working-hours calendars" disclosure listing each calendar of the companies with
  people count and its country, editable by Time Off administrators. Changing it moves no holiday.

## 2. Part B — writers by country

- `pb.holidays._create_row` takes a country (default = the company's country → today's behaviour for a
  one-country company) and writes ONE row per calendar of that company whose `pb_country_id` matches
  (default calendar and copies alike), keeping its timezone trick per calendar (pb_holidays.py:286-312; the
  copy's timezone, not the company's). Duplicate check becomes company + calendar + name + dates
  (:277-284); conflict check in `resolve_import` likewise (holiday_journey.py:135-139).
- `add`, `add_many`, `remove`, `prepare_import`, `resolve_import`, `publish_import`, workforce-setup step 5
  (`pb_workforce_setup/models/holidays.py:298-422`) accept/pass a country; `remove` removes the same
  holiday from every calendar of that country. The reference-workbook filter uses the chosen country.
- New calendar copies still copy the holidays of their origin at creation (existing behaviour); after
  creation they follow their country.
- While in `holiday_journey.py`: the user-visible sentence naming a customer (:101) is reworded without any
  customer name (R2). Leave the database gate next to it as it is and note it in the report.
- Every writer path states in its confirm text, in plain words, when existing leave will be re-counted:
  count first (Part E's counter), then "N leave requests over these dates will be re-counted and those
  people are told." No silent re-count.

## 3. Part C — display readers by country

Switch from "the company's rows" to "rows of the person's / the chosen country": the Holidays screen
(`pb.holidays._column`, `year`, `_next_anywhere`; "Compare entities" compares company × country columns —
keep the screen's wording "entities" only where it still means companies), `/my/holidays` and `next_one`
(the signed-in employee's own calendar), home card (`pb_dashboard/models/home_data.py:886-902,1216-1223`),
new-hire welcome (`pb_new_hire/models/studio_welcome.py:231-245`), team banner
(`pb_me_team/models/pb_me_team.py:361-367`), workforce set-up step 5 and its go-live cache key. De-duplicate
by name + date across calendars of one country. A one-country company must look exactly as today
(before/after test).

## 4. Part D — optional holidays (L8)

Add kind `optional` to `pb_holiday_kind` ("Optional holiday"): shown in the Holiday calendar, Holidays
screen and `/my/holidays`, NOT skipped when leave days are counted and not a paid holiday. Store it so that
stock counting ignores it (a global row with `time_type='other'` is one way — verify against
`resource_calendar.py:515-535` and the F28 readers that filter `time_type='leave'`; list any reader that
would wrongly treat it as a day off and fix or exclude it). If no storage is safe for every F28 reader, do
NOT ship it: report why and leave the kind out.

## 5. Part E — the catch-up review (officer action with preview; never automatic)

- `pb.holidays.catchup_preview(country_code)` → per calendar of that country: `missing:[{name, dates,
  kind}]` (holidays present on another calendar of the same country in the same company — or on the company
  default calendar when its country is the same — but absent here), `people` on the calendar, and for the
  missing dates `leaves_recounted` (non-refused leave of people on that calendar overlapping the dates) and
  `in_closed_pay` (of those, leave overlapping a period that has a done payslip for the person). Read-only.
- `pb.holidays.catchup_apply(country_code, calendar_id, keys, confirmed)`: Time Off administrators only;
  dates with `in_closed_pay > 0` are excluded unless the caller passes them explicitly after a second,
  separate confirmation; writes through Part B's writer; returns per holiday what was added and, per leave,
  days before → after and whether its state changed. One calendar per call; each holiday in a savepoint.
- Screen: in the Holiday calendar tab, only when something is missing: a calm amber line "N people working in
  <country> are missing M holidays" → "Review" opens the preview (holiday list, "K leave requests will be
  re-counted", closed-pay ones listed and unticked) → "Add the holidays" → a result list. Nothing missing =
  no line at all.

## 6. Part F — "Holiday calendar" tab and "Next holidays"

- Tab "Holiday calendar" (fourth tab; verb `tab_holidays`). Shared line applies (country). View switch
  "Year view · Compare countries"; year ‹ › (this year and next).
- Year view (mock-up `.yr`/`.mm`): twelve small Monday-first months; a holiday day filled in its kind's
  colour (Public holiday, Company holiday, Collective leave, Optional holiday — each ALSO distinguishable
  without colour: tooltip + the list beside); today ringed; right column: two counters ("days off in
  <year>", "still to come"), the list of the year's holidays (date tile, name, weekday, "in N days", "long
  weekend" when it touches a non-working day of that country's calendar), past ones dimmed. Line: "Holidays
  are skipped when leave days are counted, and show as H on the Leave calendar."
- Compare countries: one row per date, one column per country that has people (not per company).
- "All" countries selected → Compare countries.
- "Add a day" / "Import calendar" / "Paste a list" open the EXISTING Holidays dialogs with the country
  preselected (reuse; do not rebuild them). The HOLIDAYS rail item stays and keeps its four tabs.
- Empty country (rize today): a designed empty state — "No holidays yet for <country> in <year>" with the
  three ways to add them; never a blank grid.
- Overview gets the "Next holidays" side card (next 5 for the scope; country code shown when "All").

## 7. Part G — words, lessons, checks

vi_VN + id_ID (R5). Learn (R6): anchor `wf-holiday-calendar` (reserved); Holidays lens has no lessons today
(F47) — say so. Versions bumped in every module touched; assets listed (R15). Release note for the combined
release: new stored fields on `resource.calendar`, `resource.calendar.leaves`, `pb.holiday.batch` → all
databases upgraded together; the backfill's log lines to check per database.

## 8. Tests (numbered; report each by name)

Baseline first on a fresh copy (G2).
- **T1 upgrade is silent:** snapshot every `hr.leave` (id, state, number_of_days, write_date) and every
  holiday row (id, calendar, dates, write_date) and the mail message count; upgrade the modules; snapshots
  identical, no new messages. Run it on the kept seeded copy too.
- T2 backfill: calendar with people of one country; mixed (majority wins); empty copy (timezone rule);
  empty default (company country); idempotent.
- T3 writer: company with VN default calendar + ID copy + second VN copy → a VN holiday lands on both VN
  calendars and not on ID; duplicate refused per calendar; `remove` clears both; import batch with a country;
  one-country company behaves exactly as before (stored rows identical to the old writer's).
- T4 counting follows: after T3, a VN person's leave over the date skips it, an ID person's does not (stock
  `number_of_days`), and P2's panel names it only for the VN person.
- T5 display readers: each switched reader for a VN person vs an ID person in one company; one-country
  before/after equality.
- T6 optional holiday (if shipped): not skipped in counting, not in paid holidays, shown in the three screens.
- T7 catch-up: preview finds exactly the missing set; counts leaves; flags closed pay; apply adds only the
  ticked ones, reports before → after per leave; a leave that would go over balance — report exactly what
  stock does (refused? told?) and make the preview say it BEFORE apply; non-administrator refused;
  closed-pay dates need the second confirmation.
- T8 pay readers untouched: outputs of the listed pay/attendance readers identical before/after on fixtures.
- T9 foreign suites: pb_timeoff, pb_workforce_setup, pb_hr_payroll_formula (timezone copies),
  pb_attendance_policy, pb_time_pay, pb_dashboard, pb_new_hire, pb_me_team, pb_shift_patterns + P1 T10 pins.
- T10 translations. T11 browser: year view for a country with holidays and for an empty one; compare; add a
  day for one country and see it on the Leave calendar "H" for that country only and skipped in the Apply
  panel; the catch-up line, review and apply on a fixture; correct a calendar's country; `/my/holidays` as
  two employees of different countries; phone width; console clean.

## 9. Self-review and report

As P1 §8: `TIMEOFF2_P4_REPORT.md` including the pay-readers table (scope §0) and the release note,
feature-scoped commits, summary under 400 words, PAUSE protocol.
