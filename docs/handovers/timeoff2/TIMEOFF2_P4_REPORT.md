# TIMEOFF2 P4 — report (holidays by Country of Work, the Holiday calendar tab, the catch-up review)

Built from `TIMEOFF2_P4_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O7, A1–A22, G1–G27) and
`TIMEOFF2_FACTS.md` section D. Worktree `timeoff2`, local only (R11, R12): nothing pushed, nothing released, no
server touched. `timeoff2` was rebased onto `origin/19.1` (`e63d73bbd`) before the P4 commits (conflicts: version
lines of `pb_timeoff` / `pb_ess_workforce` manifests, `pb_ess_workforce` imports and its Vietnamese catalogue —
both sides kept).

Hero moment, as built: TIME OFF › Holiday calendar › Vietnam — the whole year on one screen (twelve small months,
each holiday filled in its kind's colour and named), and above it, only when true, the calm amber line
"4,520 people working in Vietnam are missing 4 holidays." → Review shows, per calendar, which holidays, how many
leave requests each one re-counts, and which cannot be added yet — before anything is written.

## Commits

| Commit | What |
|---|---|
| `d957b3b44` | country of work on calendars, holiday rows, import batches; pre/post-migration (SQL backfill); payroll copies carry the country |
| `bf6d0b01f` | writers and display readers by country; the re-count counter; the catch-up (server); workforce set-up step 5, new-hire welcome, team banner |
| `40518ef6e` | Holiday calendar tab, Next holidays card, catch-up review, working-hours calendars, the Holidays screen's dialogs reused, A19 key line |
| `75fddb6b2` | vi_VN + id_ID words, Learn anchor, tests |
| `8576fbca6` | repair of `pb_ess_workforce/i18n/vi_VN.po` after the rebase (G35) |
| (this commit) | report and ledger gotchas G28–G35 |

## What was built (files)

| Part | Files |
|---|---|
| A country on the data | new `pb_timeoff/models/holiday_country.py` (`resource.calendar.pb_country_id`, `resource.calendar.leaves.pb_country_id` stored compute, `pb.holiday.batch.country_id`, `pb.holidays._pb_backfill_countries`), `pb_timeoff/migrations/19.0.1.20.0/{pre,post}-migrate.py`, `pb_timeoff/__init__.py` (post-init hook calls the same backfill), `pb_hr_payroll_formula/models/employee_work_timezone.py` (`_pb_in_work_timezone(tz, company, country_code=None)`) |
| B writers | `pb_timeoff/models/pb_holidays.py` (`_create_row(..., country, kind, calendars, extra)`, `_create_one_row`, `_write_calendars`, `_country_calendars`, `_company_calendars`, `_siblings`, `add/add_many(country=)`, `remove` → all calendars of the country), `holiday_journey.py` (`prepare_import(country=)`, per-calendar conflict check, publish with kind + version in the create, reworded sentence), `pb_workforce_setup/models/holidays.py` |
| C readers | `pb_holidays.py` (`year`, `_column(country=, calendar=, strict=)`, `_company_countries`, `_next_anywhere`, `my_year` own column + own headline, `next_one` own calendar), `pb_new_hire/models/studio_welcome.py` (`_holidays(start, country_code)`), `pb_me_team/models/pb_me_team.py` (`_public_holiday` on the manager's own calendar, `time_type='leave'`) |
| E counter + catch-up | new `pb_timeoff/models/holiday_catchup.py` (`_recount`, `recount_preview`, `_touched_leaves`, `_closed_pay`, `_would_refuse`, `catchup_preview`, `catchup_apply`) |
| F tab | new `pb_timeoff/models/timeoff_holidays.py` (`get_holiday_calendar`, `get_next_holidays`, `get_work_calendars`, `set_calendar_country`), new `static/src/{js,xml,scss}/timeoff_holidays.*` (`PbtoHolidays`, `PbtoNextHolidays`), `pb_timeoff.js/.xml` (fourth tab, Overview side card), `pb_holidays.js/.xml/.scss` (dialog-only mode, company × country columns, count-first lines, remove asks first), `timeoff_calendar.xml` (key line), `pbto_icons.js` (`upload`, `list`) |
| G words, Learn | `pb_timeoff/i18n/{vi_VN,id_ID}.po` (480 → 644 / 385 → 553 msgids), `pb_workforce_setup/i18n/{vi_VN,id_ID}.po` (+2 each), `pb_learn/static/src/anchors.json` (`wf-holiday-calendar`, reserved) |
| Tests | new `pb_timeoff/tests/test_timeoff2_p4.py` (20 tests); `test_timeoff2_p3.py` (A19 key line), `test_holiday_journey.py` (one row per calendar of the country), `pb_workforce_setup/tests/test_golive.py` (stand-in writer takes keywords) |

Versions: `pb_timeoff` → **19.0.1.20.0**, `pb_hr_payroll_formula` → **19.0.1.176.4**, `pb_workforce_setup` →
**19.0.1.9.3**, `pb_new_hire` → **19.0.1.10.4**, `pb_me_team` → **19.0.1.2.4** (origin/19.1 already had 1.2.3),
`pb_learn` → **19.0.20.13.40**. Three new assets, all in the manifest. `pb_dashboard` needed no change: its home
card reads `next_one` and its Tết months read `_column` with the default (the company's country), both now by
country.

## How the payroll copies were wired (handover Part A)

`pb_timeoff` owns the field. `pb_hr_payroll_formula` does not depend on `pb_timeoff` and still does not: its
`_pb_in_work_timezone` gained `country_code=None`, its employee `create` passes the person's `payroll_country`, and
the copy gets `pb_country_id` only `if 'pb_country_id' in self._fields`. Independently, `pb_timeoff`'s
`resource.calendar.create` gives any new calendar without a country: the time zone's country when it is a payroll
copy (`pb_timezone_origin_id` in the values), else its company's country.

## Deviations from the handover (with reasons)

1. **What stock does to a request over its balance (T7) is not "refused and told".** Found and tested: stock's
   re-count first writes `state='confirm'` on every request of the company over those dates, outside its own try;
   that write runs the balance check, so ONE request already over its balance makes stock refuse the whole holiday
   create / write / unlink with its own sentence ("X does not have a valid allocation for the leave type Y to cover
   that request."). Nothing changes and nobody is told (ledger G28). So: the catch-up marks such a holiday
   "Cannot be added yet" with the sentence naming the person, does not tick it and does not try it; a forced write
   is refused by stock exactly so (test). Only closed pay needs the "second confirmation".
2. **"…and those people are told" is not what stock does.** The re-count posts an internal note on each changed
   request (`mt_note`), not a message to the person. The sentence on screen says "N leave requests over these dates
   will be re-counted; each gets a note saying what changed."
3. **The writers' live count leaves out the balance check.** On the 4,500-person copy stock's balance check over a
   busy December day takes 7–11 s (159 requests), so the Add / Paste / Import / Remove dialogs show the re-count
   count and closed pay only (0.04 s); stock itself refuses with its own sentence if a request is over its balance.
   The catch-up review always runs the check (2.7–8.5 s, behind a loading state).
4. **Workforce set-up step 5** is a one-click step with Undo; it says the count in the result toast ("N leave
   requests over these dates were re-counted.") instead of before the click. Its screen was not changed.
5. **Optional holidays (Part D) not shipped** — see "Part D" below.
6. **`pb_workforce_setup/golive.py:377` (go-live cache key) left unchanged**: it is keyed on every holiday row of
   the company, which still changes whenever any country's holiday changes (a superset — never stale).
7. **The catch-up reaches back to 1 January of this year**, not earlier: older holidays would re-count settled leave.
8. **Calendars nobody works on** are listed last in the review and not ticked; they do not count in the line.
9. **The holiday kinds keep their existing names** ("Public / festival holiday", "Collective leave", "Company
   holiday") from the existing selection, now translated, instead of the mock-up's "Public holiday".
10. **`my_year` headline** is the reader's OWN next holiday (their calendar), the other countries' columns stay
    below — the page was "every company's year" before.
11. **The Holidays screen's "Compare entities" is now "Compare calendars"** (a column is a company AND a country).

## Part D — optional holidays: NOT shipped

No storage as a holiday row is safe for every reader:
- Stock work entries (`hr_work_entry/models/hr_version.py:180-230`) turn a no-person row with `time_type='other'`
  into worked-time leave intervals — it changes work entries (payroll input) for everybody on that calendar.
- `pb_blueprint/models/blueprint_calendar.py:249-262` (payday), `pb_clock/models/clock_alert.py:258-266` (clock
  alerts), `pb_probation/models/review_journey.py:98-106` and `pb_lifecycle/models/workflow_schedule_run.py:106-118`
  (due dates), stock `hr_employee._get_public_holidays` read every no-person row without a `time_type` filter, so
  an optional day would move a payday, silence clock alerts and shift due dates.
- Fixing those means changing pay and attendance readers, which this phase must not do.
A separate small model (company, country, name, dates) that no reader of holiday rows sees would be safe; that is a
design choice for the architect. The kind list is unchanged (test `test_t6_optional_holidays_not_shipped`).

## Pay and attendance readers — the table for the owner (handover §0; no code changed)

"Company-wide" = reads every holiday of the company whatever the calendar; "own calendar" = reads the holidays on
the person's working-hours calendar (or on no calendar). Live counts from the handover.

| Reader | Reads today | If it read by the person's calendar | Who would be affected |
|---|---|---|---|
| Overtime pay rates (`pb_time_pay/models/time_pay.py:150-183`) | company-wide | a Vietnamese holiday would stop being a "holiday rate" day for Indonesian staff (and the reverse) | companies with people in more than one country: rize (239 people on 4 country calendars). Not installed on the local copy |
| Overtime week grid (`pb_time_pay/models/weekentry.py:22-33`) | company-wide (every company the user works in) | the grid offers holiday overtime only on the person's own country's holidays | same as above |
| Timesheet review flags (`pb_time_hub/models/time_hub.py:374-391`) | company-wide (through the week grid) | the "holiday" flag only on the person's own country's holidays | same as above |
| Clock payroll paid holidays (`pb_attendance_policy/models/clock_payroll.py:118-151`) | own calendar already | no change needed | — |
| Formula payroll public-holiday days (`application_payroll_source.py:400-492`) | own calendar already | no change needed | — |
| Standard payroll worked days (`om_hr_payroll/models/hr_payslip.py:431-450`) | own calendar already | no change needed | — |
| Leave counting, work entries (stock) | own calendar already | no change needed | — |

**What P4 already changes for the "own calendar" readers, without touching their code:** a holiday added AFTER the
release goes on every calendar of its country, including the payroll's per-country copies. Before, it went on the
company calendar only, so people on a copy (payobook demo: 4,504 Vietnam people on a copy; rize: 239 people on
4 country copies) did not get it in leave counting, clock pay, formula pay or worked days. After, they do — that is
the fix (FACTS F32). Holidays that already exist do not move until someone presses "Add the holidays" in the
catch-up.

T8 proof: on the seeded copy (4,520 Vietnam / 307 Indonesia / 301 Singapore people) the outputs of clock payroll's
paid holidays, the shift-pattern holiday map, formula payroll's hours per calendar and month (12 × 7 calendars),
standard payroll's holiday list for a sample of 103 people and the week grid's holiday set were dumped before and
after the upgrade: byte-identical (`cmp`).

## Tests

Local, `~/odoo19`, fresh copies of `sf_t2_base`; F10 command plus `pb_wf_kit`, `pb_updates:TestUpdatesP4`,
`pb_schedule:TestP2Sidebar`, `biz_approval_workflow:TestPeople`, `pb_approval_config:{TestInboxScopes,
TestInboxBulkBank,TestWdgapQf1Bulk}`, `pb_hiring:{TestSharedCalendar,TestLeaveMonthSeam}`, and for T9
`pb_workforce_setup`, `pb_hr_payroll_formula:TestEmployeeWorkTimezone`, `pb_attendance_policy`, `pb_dashboard`,
`pb_new_hire`, `pb_me_team`, `pb_shift_patterns`, `pb_time_hub` (all in `-u`, G6). `pb_time_pay` is not
installed on these copies.

| Run | Code | Result |
|---|---|---|
| before | P3 as committed (`169b171c1` before the rebase, exported archive) | 1,476 tests: 32 failed, 14 errors — 45 names |
| after | P4 as committed (rebased on origin/19.1, exported archive) | 1,496 tests: 32 failed, 14 errors — exactly the same 45 names; the 20 new tests all pass |

The 45 names (identical before and after): P1's 40 (TIMEOFF2_P1_REPORT.md) plus five in the suites P4 added to the run for T9, failing before P4 too: `TestMyTeamPages.test_mt6_pages_for_a_manager`, `TestMyTeamPages.test_mt6b_not_a_manager`, `TestNewHireStatic.test_s6_every_screen_sentence_is_in_the_template`, `TestShiftPatterns.test_t2_four_teams_four_on_four_off`, `TestWelcomePage.test_v05_own_asks_states_and_finish`.

T1 was repeated on the committed, rebased code on a second copy of `tf2_p3_seed`: identical again.

| # | Test | Result |
|---|---|---|
| T1 | upgrade is silent | **Pass on both copies.** Fresh copy of `sf_t2_base` (0 leaves, 3 holiday rows) and a copy of the kept seeded copy `tf2_p3_seed` (9,225 leave requests, 4 holiday rows, 70 rows with a person): every `hr.leave` (id, state, number_of_days, write_date, dates, person), every `resource.calendar.leaves` row (id, calendar, company, person, request, name, dates, type, write_date) and the counts of messages, mails, notifications, tracking values, bus rows and activities identical before and after the upgrade (`diff`: no difference). Backfill log on the seeded copy: 7 calendars given a country (Vietnam: people majority 16 and 4,504; Indonesia 307; Singapore 301; three empty ones from the company), 70 rows given their country by SQL. In the suite: `test_t1_country_correction_writes_no_holiday_row`, `test_t2_backfill_rules_and_idempotent` (snapshot equal) |
| T2 | backfill | Pass — `test_t2_backfill_rules_and_idempotent` (majority 3 of 5 wins; empty copy → its time zone; empty calendar → company country; second run changes nothing), `test_t2_new_copy_gets_its_country` |
| T3 | writers | Pass — `test_t3_a_vn_holiday_lands_on_both_vn_calendars_only`, `test_t3_default_country_and_id_holiday`, `test_t3_import_batch_with_a_country`, `test_t3_one_country_company_rows_identical_to_the_old_writer` |
| T4 | counting follows | Pass — `test_t4_counting_follows_the_country` (stock days 4 for the Vietnam person, 5 for the Indonesia person; the request panel names the holiday only for the first) |
| T5 | display readers | Pass — `test_t5_readers_go_by_the_persons_calendar` (next_one, my_year column and headline, Holidays screen columns, team banner, new-hire welcome), `test_t5_one_country_company_column_unchanged` |
| T6 | optional holiday | Not shipped — `test_t6_optional_holidays_not_shipped` |
| T7 | catch-up | Pass — `test_t7_preview_finds_the_missing_set_and_counts`, `test_t7_apply_adds_only_the_ticked_and_reports_before_after` (5 → 4 days), `test_t7_closed_pay_needs_the_second_confirmation`, `test_t7_a_request_over_its_balance_blocks_the_holiday_and_is_said_first` (non-administrator refused in the apply test) |
| T8 | pay readers untouched | Pass — dumps identical (above) |
| T9 | foreign suites | Pass — `pb_timeoff`, `pb_workforce_setup`, `pb_hr_payroll_formula:TestEmployeeWorkTimezone`, `pb_attendance_policy`, `pb_dashboard`, `pb_new_hire`, `pb_me_team`, `pb_shift_patterns`, `pb_time_hub`, P1 T10 pins (`pb_mission`, `pb_wf_kit`, `pb_learn`, `pb_schedule:TestP2Sidebar`, `pb_updates:TestUpdatesP4`), `pb_ess_workforce`, `pb_leave_setup`, `pb_hiring` calendar seams, approval inbox tests: same names failing before and after. Two older tests were changed because the behaviour changed on purpose (see commit `bf6d0b01f`) |
| T10 | translations | Pass — `test_t10_new_words_in_both_languages`, `test_t10_no_tenant_name_and_no_odoo_in_new_files`; every new template term (Odoo's own extractor) and `_t()`/`_()` string has a vi + id entry with its flag; `PoFileReader` parses all four files; `msgfmt --check-format`: the same 2 old duplicate msgids per `pb_timeoff` file (G12), nothing new; no msgstr says "Odoo" |
| T11 | browser | Pass with limits — below |
| extra | `test_tab_year_compare_and_next`, `test_tab_access`, `test_recount_preview_counts_before_writing` | Pass |

### Speed (seeded copy, 4,520 people in one country; ORM cache cleared)

| Call | Time |
|---|---|
| `get_holiday_calendar` Vietnam / All | 0.28 s / 0.15 s |
| `get_next_holidays` / `get_work_calendars` / Holidays screen `year` | 0.10 / 0.16 / 0.10 s |
| the dialogs' count (`recount_preview`, one busy December day) | 0.04 s |
| `catchup_preview` (with counts and the balance check) | 2.7–8.5 s |
| taking one holiday off (stock re-count of 159 requests) | 17.6 s (stock's own cost; the button says "Taking it off…") |

### T11 browser (headless Chrome via Playwright at 1,440 × 900 and 390 × 844; seeded copy `tf2_p4_seed`; walk logins made on the copy only)

Seen on screen: four tabs; Overview with "Next holidays" (country codes on "All"); Holiday calendar on "All" →
Compare countries (Indonesia / Singapore / Vietnam columns) with the amber line; Vietnam → Year view (twelve months,
18 Dec filled green, today ringed, weekends shaded, "1 days off… 1 still to come", "Friday · in 9 days · long
weekend"); next year; Compare switch; Indonesia → the empty state "No holidays yet for Indonesia in 2026" with the
three ways; "Add a day" opened the Holidays screen's own dialog titled "DEMO Farms · Indonesia", counted, added →
the year view showed it; Leave calendar › By person: Indonesia rows show the "H" cell on 23 Dec
("… · Wed 23 Dec · DEMO Walk holiday ID · Public / festival holiday"), Vietnam rows only their own 18 Dec; the request
panel's counter skipped 23 Dec for an Indonesia person ("DEMO Walk holiday ID (holiday), not counted", 2 days) and
not for a Vietnam person (3 days); the key line "H = holiday in that person's country"; "Paste a list" (count:
"It goes on 2 working-hours calendars of this country. 13 leave requests…") and "Import calendar" (country picker)
opened and closed; the catch-up Review (calendars with people first, "Nobody works on this calendar…"), "Add the
holidays" → "1 holiday added to Standard 40 hours/week." and the result list, the line then dropped to 4,504
people; Working-hours calendars (people, holidays this year, country pickers), a country changed → "Saved. No
holiday was moved."; the Holidays screen with "DEMO Farms · Vietnam / · Indonesia / · Singapore" columns, the
remove dialog "Take this day off the calendar? … 7 leave requests over these dates will be re-counted…";
`/my/holidays` as a Vietnam employee (Vietnam column first) and an Indonesia employee (Indonesia column first);
Vietnamese: tabs "Tổng quan · Số dư · Lịch nghỉ phép · Lịch ngày lễ", "Ngày lễ sắp tới", "4.504 người làm việc
tại Việt Nam đang thiếu 3 ngày lễ.", key "L = ngày lễ ở quốc gia của người đó". 390 px: the page is 390/390 wide
(never scrolls sideways), the review fits (367 px), Compare scrolls inside its own box. Console: no errors from
these screens (the only 500s are the copied filestore's missing favicon / images, G10).

Not seen on screen: the remove finishing (it took 17.6 s; the server answered 200 and `/my/holidays` then showed
the day gone); the home card's "Next:" line on `/my` (the employee home of this copy draws other cards; `next_one`
is covered by T5); the "Add it anyway" box (no closed payslip on the copy; covered by T7); a holiday blocked by an
over-balance request on screen (covered by T7); the Overview card and tab in Indonesian; the Workforce set-up step 5
toast.

## Release note (for the combined release)

- Modules: `pb_timeoff` 19.0.1.20.0, `pb_hr_payroll_formula` 19.0.1.176.4, `pb_workforce_setup` 19.0.1.9.3,
  `pb_new_hire` 19.0.1.10.4, `pb_me_team` 19.0.1.2.4, `pb_learn` 19.0.20.13.40 (plus P1–P3's).
- **New stored fields**: `resource.calendar.pb_country_id`, `resource.calendar.leaves.pb_country_id`,
  `pb.holiday.batch.country_id` → every database with `pb_timeoff` is upgraded together (one addons directory).
  The pre-migration adds the columns empty; the post-migration fills them by SQL; no holiday row or leave request is
  written, nobody is told anything (T1).
- **Log lines to check per database** (`pb_timeoff.models.holiday_country`): one
  `pb_timeoff P4 backfill: calendar <id> (<name>) -> <code>, from people on it (<n>) | time zone <tz> | company
  country` per calendar, any `left without a country`, and the summary `pb_timeoff P4 backfill: N calendars given a
  country, M holiday rows and K import batches given their country (no holiday row written through the ORM)`. Expect
  on rize the four country copies → VN / IN / SG / ID by their people and the company calendar → the company's
  country.
- After the upgrade: on each database look at TIME OFF › Holiday calendar for the amber catch-up line; it changes
  nothing by itself. Purge `/web/assets/%` and restart (new assets, code translations).

## Open questions for the architect

1. **Pay readers** (table above): should overtime pay, the week grid and the timesheet flags read the person's own
   calendar? Owner decision.
2. **Optional holidays**: a separate small model (never a holiday row) is the only safe store. Build it in P5?
3. **Calendars nobody works on** still receive every new holiday of their country (each costs one stock re-count of
   the company's leave over that day). Skip them in the writer, and let the catch-up add them when someone moves on?
4. **Stock refuses a holiday change when one request over those dates is over its balance** (G28). On a big company
   that can block HR from adding a national holiday until someone fixes that request. Worth a guided "fix that
   request" path?
5. The rest of the Holidays screen (hero, policy reference, review panel) still has no Vietnamese or Indonesian
   (G33) — fold into P5's language sweep?
6. People whose Country of Work differs from their calendar's country are now counted in "Working-hours
   calendars" ("N people here work in another country"); moving them is an owner decision (F30.6) — a guided action
   in P5?
