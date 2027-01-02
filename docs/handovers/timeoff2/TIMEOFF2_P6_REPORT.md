# TIMEOFF2 P6 — report (overtime pay, the overtime week grid and the timesheet flag follow the person's own country)

Built from `TIMEOFF2_P6_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O11, A1–A27, G1–G44). Worktree `timeoff2`,
local only: nothing pushed, nothing released, no server touched. Rebased on `origin/19.1` before the commits.

Hero moment, as built: the overtime week grid for a company with Vietnam and Indonesia staff. A Vietnamese holiday offers
public-holiday overtime only on the Vietnam rows; the Indonesia rows offer weekday overtime that day; one calm line above the
grid says "Public holidays follow each person's country of work. Not a holiday for 8 people here: Thu 10 Dec." Public-holiday
overtime that was already on file for an Indonesia person that day stays on screen, locked, at its 300% rate, and nothing can
be added on top of it.

## Commits

| Commit | What |
|---|---|
| `bfa7f3724` | `TIMEOFF2 P6: overtime and the timesheet flag follow each person's own public holidays` — helper + impact read (pb_timeoff), per-row seam + header line (pb_hr_workforce), the three readers and the history guards (pb_time_pay, pb_time_hub), vi + id, tests |
| (this commit) | this report, ledger G45–G50 |

## What was built (files)

| Part | Files |
|---|---|
| The rule (one helper) | new `pb_timeoff/models/holiday_people.py`: `pb.holidays._pb_holiday_dates_for(employees, date_from, date_to)` → `{employee id: {date: name}}`, `_pb_person_calendars` (one SQL read, G23), `_pb_holiday_rows`, `_pb_row_local_days`, `_pb_company_holiday_dates` (the old rule, for the impact only) |
| Who is affected | same file: `pb.timeoff.overtime_holiday_impact(date_from, date_to)` (pay rights only), `_pb_ot_impact` |
| Reader 1 — overtime rates | `pb_time_pay/models/time_pay.py`: `_person_holiday_days`, `_moved_holidays`; `_week` reads the person's own set; `_close_payload` guard (below) |
| Reader 2 — week grid | `pb_hr_workforce/models/attendance_weekentry.py`: new seam `_holidays_by_employee` (default = the old single set), read per row in `get_week_entries` and per cell in `save_week_entries`; `pb_time_pay/models/weekentry.py`: the per-person override, `_pb_p6_marks` (locked legacy cells + the header line), `_save_ot` guard; `pb_hr_workforce/static/src/{js,xml,scss}/attendance_weekgrid.*` (the line) |
| Reader 3 — timesheet flag | `pb_time_hub/models/time_hub.py` `_person_week`: reads the grid's per-person seam |
| Words | `pb_time_pay/i18n/{vi_VN,id_ID}.po` (+4 each), `pb_timeoff/i18n/{vi_VN,id_ID}.po` (+3 each; "No country set" already existed) |
| Tests | new `pb_time_pay/tests/test_timeoff2_p6.py` (11 tests) |

Versions: `pb_timeoff` **19.0.1.22.0**, `pb_hr_workforce` **19.0.4.26.0**, `pb_time_pay` **19.0.1.2.0**, `pb_time_hub`
**19.0.1.6.4**. No new field, no migration, no data file, no new asset file (three existing asset files changed).

Dependencies: none added. `pb_time_pay` already reaches `pb_timeoff` through `pb_ess_workforce` (which depends on
`pb_timeoff` and `pb_time_hub`); it still calls the helper only if it exists (`_person_holiday_days` returns `None` → the old
company-wide set). `pb_time_hub` does not depend on `pb_timeoff`; it reads the grid's seam in `pb_hr_workforce` (its own
dependency), which `pb_time_pay` fills; without `pb_time_pay` the seam answers the old single set.

## The rule as built (deviation 1 — read this first)

A public-holiday row (no resource, `time_type='leave'`) of the person's company is a holiday for them when it sits on **no
calendar**, on **their own working-hours calendar**, or on **another calendar of the same country of work** as theirs
(`resource.calendar.pb_country_id`; no country on either side compares equal, i.e. today's behaviour). The person's calendar
is their current version's, else the company's default. Days are read in the row's own calendar's time zone.

The handover's rule was "own calendar or no calendar". I added the same-country clause because, without it, every holiday
written before P4 (it sits on the company calendar only) would stop being a holiday for overtime for everybody on a payroll
time-zone copy **of the same country** — on the seeded copy that is 4,504 Vietnam people losing every Vietnam holiday not yet
caught up; on live, the payobook demo and any rize person on a copy. That is not what O9 asks ("the person's own country's
holidays") and it would be a big pay change nobody asked for. The added clause makes the new set sit between the two: what
stock leave counting gives ⊆ what P6 gives ⊆ what the old reader gave. Nobody gains a holiday; only a holiday of ANOTHER
country (or a day the old reader invented, below) is lost. Also: the handover said this is "the same rule clock payroll
uses" — it is not (G45): clock payroll adds the company default calendar for everybody.

Found on the way (G47): the old reader read every row in the company calendar's time zone, so a holiday written on a
Ho Chi Minh or Jakarta copy of a UTC company calendar covered two days — the day BEFORE the holiday was also a
public-holiday overtime day for everyone. Reading each row in its own zone removes that day. It shows in the impact table as a
lost day (e.g. "Thu 17 Dec 2026" for 4,520 Vietnam people on the seeded copy, the real holiday being Fri 18 Dec).

## §2 — How each result is stored, and how history is protected

| Reader | What it decides | Where the result is stored | Recomputed by? |
|---|---|---|---|
| Overtime rates (`pb.time.pay._week`) | the KIND of a suggestion (holiday / weekend / weekday) and whether a day can have late minutes | only when a manager presses Accept: a new `hr.overtime.request` with `overtime_type` fixed at creation; Dismiss: `pb.time.ot.dismiss.kind`; Confirm/Excuse: `pb.time.late.minutes` | nothing. `_week` is pure and is read live by the Close |
| Week grid (`_holidays_by_employee`) | which overtime chips a cell offers; `_save_ot` refuses a kind that does not apply | `hr.overtime.request.overtime_type`, set when the cell is saved | nothing |
| Timesheet flag (`_person_week`) | the "holiday" chip in the person drawer | not stored | — |

The rate of a request: `overtime_config_id` (stored compute, depends on `overtime_type` and `company_id` only — never on a
holiday) → `rate_multiplier` (stored related). Payslips read approved requests by their stored `overtime_type` (bridge input
`OTHRS300` = holiday). A done payslip is never recomputed. So **nothing already entered is ever re-rated by P6**: the upgrade
adds no field and runs no migration; no stored value depends on the holiday readers; no routine recomputes them.

Two guards were still needed, because a day that stops being a holiday for someone (a "moved" day) would otherwise invite a
second entry for hours already entered as public-holiday overtime:
- **Close**: on a moved day that already has public-holiday overtime (or a dismissed one) for that person, the punches are not
  offered again as weekday / rest-day overtime, and no late minutes are shown for that day (it was treated as a holiday).
- **Week grid**: such an entry stays on screen (locked, "Entered when this day was a public holiday for everyone. It keeps its
  rate; change it on the overtime request.") and the weekday / rest-day cells of that day are locked ("Public-holiday
  overtime is already on file for this person on this day."); `_save_ot` refuses them (`locked`) even from a crafted call.
Both apply only to moved days, so a one-calendar company is untouched by them.

**Open entries are NOT changed by the code.** A draft or submitted public-holiday entry on a moved day keeps its kind; if it is
approved it is paid at the holiday rate. The impact table lists them so HR can look at them before release (see open question 1).

History result: **guaranteed for every path found** — proven by the unit test T5 and by the copy dumps (T5/T8 below).

## §3 — Who is affected

- Method: `pb.timeoff.overtime_holiday_impact(date_from, date_to)` (default: this calendar year; at most two years;
  administrators and payroll managers only, others get "Only people who can see pay can see who is affected."). Per company ×
  Country of Work: each date that stops being a holiday for some people, how many people, the public-holiday overtime on that
  date still open (draft / submitted, with hours) and approved (kept). Hours only, no money anywhere in the answer.
- **READ-ONLY SQL for a live database** (one `SELECT`, run inside `BEGIN READ ONLY;`, 0.4 s on the 5,128-person copy; it
  produced exactly the same table as the method on the dump copy, row for row):

```sql
-- TIMEOFF2 P6 — who is affected when overtime follows each person's own country's holidays.
-- READ-ONLY (SELECT only). Needs pb_timeoff >= 19.0.1.20.0 (pb_country_id columns) and pb_hr_workforce.
-- Change the two dates in `params`.
WITH params AS (
    SELECT DATE '2026-01-01' AS d_from, DATE '2027-12-31' AS d_to
), co AS (
    SELECT c.id AS company_id, c.name AS company, p.country_id AS co_country,
           c.resource_calendar_id AS co_cal, NULLIF(p.tz, '') AS partner_tz,
           COALESCE(NULLIF(cc.tz, ''), NULLIF(p.tz, ''), 'UTC') AS co_tz
      FROM res_company c
      LEFT JOIN resource_calendar cc ON cc.id = c.resource_calendar_id
      LEFT JOIN res_partner p ON p.id = c.partner_id
), hol AS (
    SELECT l.id, l.company_id, l.calendar_id, l.name, l.date_from, l.date_to,
           COALESCE(rc.pb_country_id, co.co_country) AS row_country,
           co.co_tz,
           CASE WHEN l.calendar_id IS NULL THEN co.co_tz
                ELSE COALESCE(NULLIF(rc.tz, ''), co.partner_tz, 'UTC') END AS row_tz
      FROM resource_calendar_leaves l
      JOIN co ON co.company_id = l.company_id
      LEFT JOIN resource_calendar rc ON rc.id = l.calendar_id
      CROSS JOIN params
     WHERE l.resource_id IS NULL AND l.time_type = 'leave'
       AND l.date_from <= (params.d_to + 1) + TIME '23:59:59.999999'
       AND l.date_to >= (params.d_from - 1)
), old_days AS (          -- before P6: every row of the company, read in the company calendar's zone
    SELECT DISTINCT h.company_id, g.day::date AS day
      FROM hol h CROSS JOIN params
     CROSS JOIN LATERAL generate_series(
           ((h.date_from AT TIME ZONE 'UTC') AT TIME ZONE h.co_tz)::date,
           ((h.date_to AT TIME ZONE 'UTC') AT TIME ZONE h.co_tz)::date, INTERVAL '1 day') AS g(day)
     WHERE g.day::date BETWEEN params.d_from AND params.d_to
), people AS (
    SELECT e.id AS employee_id, e.company_id,
           COALESCE(e.pb_leave_country_id, co.co_country) AS country_of_work,
           COALESCE(v.resource_calendar_id, co.co_cal) AS cal,
           COALESCE(rc.pb_country_id, co.co_country) AS cal_country
      FROM hr_employee e
      JOIN co ON co.company_id = e.company_id
      LEFT JOIN hr_version v ON v.id = e.current_version_id
      LEFT JOIN resource_calendar rc ON rc.id = COALESCE(v.resource_calendar_id, co.co_cal)
     WHERE e.active
), places AS (
    SELECT DISTINCT company_id, cal, cal_country FROM people
), new_days AS (          -- after P6: no calendar, own calendar, or a calendar of the same country
    SELECT DISTINCT pl.company_id, pl.cal, g.day::date AS day
      FROM places pl
      JOIN hol h ON h.company_id = pl.company_id
               AND (h.calendar_id IS NULL OR h.calendar_id = pl.cal
                    OR h.row_country IS NOT DISTINCT FROM pl.cal_country)
     CROSS JOIN params
     CROSS JOIN LATERAL generate_series(
           ((h.date_from AT TIME ZONE 'UTC') AT TIME ZONE h.row_tz)::date,
           ((h.date_to AT TIME ZONE 'UTC') AT TIME ZONE h.row_tz)::date, INTERVAL '1 day') AS g(day)
     WHERE g.day::date BETWEEN params.d_from AND params.d_to
), lost AS (
    SELECT p.employee_id, p.company_id, p.country_of_work, od.day
      FROM people p
      JOIN old_days od ON od.company_id = p.company_id
     WHERE NOT EXISTS (SELECT 1 FROM new_days nd
                        WHERE nd.company_id = p.company_id AND nd.cal = p.cal AND nd.day = od.day)
), ot AS (
    SELECT l.company_id, l.country_of_work, l.day,
           count(*) FILTER (WHERE r.state IN ('draft', 'submitted')) AS open_entries,
           coalesce(sum(coalesce(nullif(r.actual_hours, 0), r.planned_hours))
                    FILTER (WHERE r.state IN ('draft', 'submitted')), 0) AS open_hours,
           count(*) FILTER (WHERE r.state = 'approved') AS approved_entries,
           coalesce(sum(coalesce(nullif(r.approved_hours, 0), nullif(r.actual_hours, 0), r.planned_hours))
                    FILTER (WHERE r.state = 'approved'), 0) AS approved_hours
      FROM lost l
      JOIN hr_overtime_request r ON r.employee_id = l.employee_id AND r.date = l.day
                                AND r.overtime_type = 'holiday' AND r.state <> 'refused'
     GROUP BY 1, 2, 3
)
SELECT co.company_id, co.company, ctry.code AS country_of_work, l.day,
       to_char(l.day, 'Dy DD Mon YYYY') AS label,
       count(DISTINCT l.employee_id) AS people,
       coalesce(max(ot.open_entries), 0) AS open_entries, coalesce(max(ot.open_hours), 0) AS open_hours,
       coalesce(max(ot.approved_entries), 0) AS approved_entries,
       coalesce(max(ot.approved_hours), 0) AS approved_hours
  FROM lost l
  JOIN co ON co.company_id = l.company_id
  LEFT JOIN res_country ctry ON ctry.id = l.country_of_work
  LEFT JOIN ot ON ot.company_id = l.company_id AND ot.country_of_work IS NOT DISTINCT FROM l.country_of_work
              AND ot.day = l.day
 GROUP BY co.company_id, co.company, ctry.code, l.day
 ORDER BY co.company_id, ctry.code, l.day;
```

  Run per database: `psql -d <db> -c "BEGIN READ ONLY" -f impact.sql` (the five databases: payobook, payobook_template,
  p0clone, rize, sudima — never abm). On a database without `pb_time_pay` the overtime columns are 0 (only the week grid's
  per-row change and the timesheet flag can matter there, and only if `pb_time_pay` is installed — the seam answers the old set
  otherwise). Note: the OLD week grid used every company the user had selected, not only the person's company; the SQL (and
  the method) compare against the person's own company, which is what the Close and the pay used.

- On screen: the one line in the week grid's header (above). It appears only when a day of the shown week is a public holiday
  for some people on the page and not for others, and names the days and how many people.

## Deviations from the handover

1. **The rule adds "a calendar of the same country"** (above). Without it, same-country people on calendar copies lose
   holidays that were never caught up.
2. **Rows are read in their own calendar's time zone**, not the company calendar's: the spurious "day before" disappears (G47).
   In a one-calendar company nothing changes (proven).
3. **The grid needed a seam in `pb_hr_workforce`** (`_holidays_by_employee`, default = the old single set) — the handover named
   only `pb_time_pay/models/weekentry.py`, but the grid's applicability is decided in `pb_hr_workforce` with no employee (G46).
4. **Two history guards** (Close and grid, §2) — not in the handover; needed so that a now-normal day cannot be paid twice.
5. **No money** in the impact read at all (hours only), rather than money for pay viewers: nothing in P6 needs a wage, and the
   read is gated to pay viewers anyway.
6. **The header line is computed on the server** (one `holiday_note` key on the grid payload; empty when nothing to say) and
   leaves out days that are nobody's holiday any more (the G47 day), so it never says "not a holiday" about a day that is
   nobody's holiday.
7. The person's calendar is their CURRENT one (as the overtime reader already used for working hours), not the calendar of the
   version valid on that date.

## Tests

Local, `~/odoo19`, fresh copies of `sf_t2_base`, `-i pb_time_pay` (not installed on these copies) and `-u` of
`pb_timeoff, pb_time_hub, pb_timesheet_approval, pb_attendance_policy, pb_ess_workforce, pb_hr_workforce, pb_close,
pb_young_worker, pb_business_trip, pb_leave_setup, pb_mission, pb_wf_kit`, the same modules as test tags plus `/pb_time_pay`.

| Run | Code | Result |
|---|---|---|
| before | P5 as on the branch (`b632c3a1e`, exported archive) | 884 tests: 13 failed, 20 errors — 32 names |
| after | P6 (exported working tree) | 895 tests: 13 failed, 20 errors — **exactly the same 32 names**; the 11 new tests all pass |
| final | the last code (the header line leaves out days that are nobody's holiday), suites `pb_time_pay`, `pb_time_hub`, `pb_hr_workforce` | 146 tests: 1 failed, 1 error — `TestLatePageHttp.test_l3_pages_as_real_portal_logins`, `TestWeekEntry.test_06_submit_week_and_approve`, both in the 32 baseline names; the 11 P6 tests pass |

The 32 names (before = after): `TestBusinessTrip.test_01…test_07, test_12` (8, pb_business_trip), `TestHolidaysFacade.
test_a_company_with_a_calendar_can_be_given_a_day` (December only, F11), `TestHolidaysFacade.test_a_run_of_days_counts_as_a_
run_of_days`, `TestLatePageHttp.test_l3_pages_as_real_portal_logins` (pb_time_pay), the six `TestLeaveRules` baseline names,
`TestP3aEmbeddability.test_every_lens_component_declares_the_embedded_prop`, `…_template_branches_on_embedded`,
`TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install`, four `TestT3bClockPages` (HTTP),
`TestTimeoff.test_03_approve_and_refuse`, `test_05_balance_math`, `TestWdgapQf3.test_09_cancel_an_approved_leave`,
`TestWdgapQf3Http.test_qf3_http_page_apply_preview_withdraw`, `TestWeekEntry.test_06_submit_week_and_approve`,
`TestWf2p6cAskAgainHttp.test_http_page_ask_again`, `TestYoungWorker.test_09b_the_generic_path_appends_after_super`.

| # | Test | Result |
|---|---|---|
| T1 | one-calendar company identical | **Pass.** `test_t1_one_calendar_company_is_exactly_as_before` (person set == company set; `_week` JSON identical with and without the helper; grid seam == old `_holidays`; person-week flags identical). On the dump copy: a company whose 4 people and 4 holiday rows sit on one Ho Chi Minh calendar — every reader output (per-person set, grid set, suggestions + late minutes for 30 weeks, full grid payloads, person-week flags) **byte-identical** before/after (`co767` in the compare) |
| T2 | two countries | **Pass.** `test_t2_each_person_reads_their_own_countrys_holidays`, `test_t2_holiday_rate_follows_the_person` (VN day: holiday for VN, normal + late minutes for ID; ID day the reverse; a no-calendar day holiday for both), `test_t2_without_the_helper_everything_is_as_before` |
| T3 | week grid | **Pass.** `test_t3_the_grid_offers_holiday_overtime_on_each_persons_own_days` (chips per row; save: holiday on a foreign day refused `notapplicable`, weekday accepted, holiday on own day accepted), `test_t3_no_line_when_nobody_is_touched` |
| T4 | timesheet flag | **Pass.** `test_t4_the_timesheet_flag_follows_the_person` |
| T5 | history | **Pass.** `test_t5_history_does_not_move` (approved 3 h holiday overtime on a now-foreign day + a paid, done payslip carrying it: kind, rule, rate 3.0, hours, state, write date and every payslip line identical after the Close, the grid read, a refused weekday save, the person week and a forced recompute of the rule/rate; no weekday suggestion and no late minutes for that day), `test_t5_a_draft_payslip_still_pays_the_holiday_rate`. **On the copy:** fixture with approved, draft and submitted public-holiday overtime on moved days, a done payslip with `OTHRS300 = 3`, confirmed late minutes; after the upgrade every path was run and COMMITTED (grid reads, `_week`, person weeks, a refused save, forced recompute of `overtime_config_id`, `rate_multiplier`, `name` on every request, the impact read): the SQL dump of overtime, payslips, payslip lines, late rows, dismissals, attendances, holiday rows, leave, calendars, employees and message counts is **identical** to the one taken right after the upgrade |
| T6 | untouched readers | **Pass.** P4's T8 recipe on the dump copy before/after: clock payroll paid holidays, shift-pattern holiday map, formula payroll hours per calendar per month (8 calendars × 14 months), stock public holidays for every person of both companies, stock leave durations — **byte-identical** |
| T7 | impact | **Pass.** `test_t7_who_is_affected` (dates, people, open 1 / 2 h, approved 1 / 3 h, holiday name; a no-calendar day is nobody's loss; no money words in the answer; refused for an attendance officer and an attendance manager without pay rights). The method and the SQL gave the same 11 rows on the dump copy |
| T8 | silent upgrade | **Pass.** Dump copy (P5 + `pb_time_pay`, fixture above) upgraded to P6: holiday rows (incl. write dates), leave, overtime requests, late rows, dismissals, payslips, payslip lines, attendances, calendars, employees, and the counts of messages, mails, notifications, tracking values, bus rows, activities, allocations — `diff`: **no difference**. Upgrade log: no ERROR |
| T9 | foreign suites | **Pass** — the run above (same 32 names) |
| T10 | browser | **Pass with limits** — below. `test_t10_new_words_in_both_languages_and_no_brand` (vi + id for the 7 new strings, no "Odoo" / tenant names). `PoFileReader` parses the four `.po` files (pb_time_pay vi 209 / id 209 rows, pb_timeoff vi 981 / id 951); `msgfmt --check-format`: pb_time_pay 0 errors; pb_timeoff the same 2 old duplicates per file (G12), nothing new |

### What changes on the dump copy (company with VN 19 / ID 7 / SG 1 people; who is affected, Dec 2026 – Dec 2027)

| Country of Work | Dates that stop being a holiday | People | Open holiday overtime | Approved (kept) |
|---|---|---|---|---|
| Indonesia | 1 Jan (New Year, VN calendar), 4 Jan (the G47 day), 6 Feb, 1 May | 7 | 1 entry, 2 h | 1 entry, 3 h |
| Singapore | 1 Jan, 4 Jan, 5 Jan (Indonesia day), 6 Feb, 1 May | 1 | 1 entry, 2 h | 0 |
| Vietnam | 4 Jan (the G47 day), 5 Jan (Indonesia day) | 19 | 0 | 0 |

Nobody gained a holiday (checked over every person). On the 4,520-person seeded copy (`tf2_p5_seed`, SQL only): Indonesia 307
and Singapore 301 people lose 17–18 Dec, 1 Jan, 4 Jan, 6 Feb, 1 May (Vietnam's); 4,520 Vietnam people lose only 17 Dec (the G47 day).

### T10 browser (headless Chrome via Playwright, G18; copy `tf2_p6_walk` = the dump copy + a Vietnam holiday on Thu 10 Dec on the Vietnam calendars and an approved public-holiday entry for an Indonesia person that day; walk login made on the copy only)

Seen on screen, 1,440 px and 390 px, console clean on both: Weekly Entry with the line "Public holidays follow each person's
country of work. Not a holiday for 8 people here: Thu 10 Dec." under the toolbar; at 390 px the line wraps inside the page
(page 390 / 390 wide, no sideways scroll). The cell editor for the Indonesia person on Thu 10 Dec: "Vietnam — Public Holiday
Overtime 300% APPROVED 3" locked with "Entered when this day was a public holiday for everyone. It keeps its rate; change it on
the overtime request." and "Vietnam — Weekday Overtime 150%" locked with "Public-holiday overtime is already on file for this
person on this day." Read from the same page's server call: another Indonesia person that day offers weekday overtime (no
holiday chip); a Vietnam person offers public-holiday overtime (no weekday chip). The line and the lock text in Vietnamese and
Indonesian through the server call ("Ngày lễ theo quốc gia làm việc của từng người. Không phải ngày lễ của 8 người ở đây: Th 5
10 thg 12." / "Hari libur mengikuti negara tempat kerja tiap orang. Bukan hari libur bagi 8 orang di sini: Kam 10 Des.").

Not seen on screen: the line inside the Time hub's Week Grid lens (same component, embedded margin only); the screen in
Vietnamese or Indonesian (checked through the server call only); the timesheet person drawer's "holiday" chip (covered by T4);
the Close board's suggestions and late minutes on a moved day (covered by T2/T5); the 390 px grid itself is the pre-existing
layout (the ceilings rail sits beside the grid) — not changed here. The impact read has no screen (by design; the owner gets
the SQL table).

## Release

- Modules: `pb_timeoff` 19.0.1.22.0, `pb_hr_workforce` 19.0.4.26.0, `pb_time_pay` 19.0.1.2.0, `pb_time_hub` 19.0.1.6.4.
- **Risk tier: risky** (changes what overtime pay a NEW entry gets in companies with people in more than one country). The
  upgrade itself is silent (no field, no migration, T8). Run the impact SQL on the five databases first and show the owner (O9).
- After the upgrade: purge `/web/assets/%` and restart (JS / XML / SCSS of the week grid changed).
- Depends on P4's `pb_country_id` columns (live since 19.0.1.20.0).

## Open questions for the architect / owner

1. **Open public-holiday overtime on a day that is no longer that person's holiday** (draft / submitted) keeps its kind and
   would be paid at the holiday rate if approved. Leave as is (the manager decides per entry; the impact table lists them), or
   should P6 refuse to approve such an entry?
2. **Clock payroll** gives paid holidays from the company calendar to everybody (G45), so for clock pay an Indonesia person still
   gets a Vietnam holiday on the company calendar as a paid holiday. Out of scope here; align it with this rule later?
3. **The same-country clause** (deviation 1) is wider than stock leave counting, which only reads the person's own calendar.
   Leave counting and overtime now agree once the P4 catch-up has put every holiday on every calendar of its country; until
   then overtime is the more generous one. Accept?
4. **People whose Country of Work differs from their calendar's country** follow their CALENDAR's country here (as leave
   counting does). Moving them stays the P4 open item.
