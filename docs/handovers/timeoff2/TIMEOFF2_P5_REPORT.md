# TIMEOFF2 P5 — report (Leave records, Change a balance, Reports, the carried items, close-out)

Built from `TIMEOFF2_P5_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O8, A1–A26, G1–G36) and
`TIMEOFF2_FACTS.md`. Worktree `timeoff2`, local only: nothing pushed, nothing released, no server touched. P5 is a
SECOND release on top of the live 19.0.1.20.0 (O8) — see `TIMEOFF2_CLOSEOUT.md`.

Hero moment, as built: TIME OFF › Reports — one screen with five figures (days taken, booked, left, % used or booked,
days that will expire by the configured cut-off), taken / booked / left by department, month by month (each leave split
over the days it counts), by kind of leave, the value of annual leave not yet taken (pay viewers only), who must use
days before the cut-off (with Remind) and who has had no break.

## Commits (on `timeoff2`, rebased on `origin/19.1` = `55fb9fc12`)

The rebase only brought documents from other work (HUDDLE, the deployment log) underneath; the tests and checks below
ran on the same code under the commits' earlier ids. The translation files were parsed again after the rebase
(PoFileReader: pb_timeoff vi 978 / id 948 rows, pb_ess_workforce vi 354 / id 46; msgfmt: the same two old duplicates).

| Commit | What |
|---|---|
| `bfadf1441` | A20 "too many off" per department; A21 Calendar opens a request read-only (pb_hiring) |
| `3902a5e6a` | the correction table + stock override, Leave records, Change a balance, Reports, Overview number, A10 line, My Leave / request panels, tests |
| `c55c855f9` | vi_VN + id_ID for P5, the Indonesian sweep, the Holidays screen words |
| `8db1849a7` | Learn: anchors, L21 / sc_wftime wording, the practice copy's six tabs |
| `934bca000` | Holidays screen month / weekdays / badges in the reader's language (found in the walk) |
| `421e26ad4` + this | report, close-out, ledger G37–G44 |

## What was built (files)

| Part | Files |
|---|---|
| B correction | new `pb_timeoff/models/leave_correction.py` (`pb.leave.correction`; `hr.employee._get_consumed_leaves` override; `hr.leave.allocation._pb_unit_ratio`); `pb_timeoff.py` (`_pb_expired_allocs` per allocation, memoised under the old fingerprint + the corrections'; `_pb_expired_parts` output unchanged; `_pb_balance_numbers` subtracts `_pb_correction_live`; old board reads `balance`); `timeoff_tabs.py` (ledger `corrected`; one bulk record builder `_record_entries`; card `corrected`); `timeoff_request.py` (panel ledger `corrected`); security CSV + company rule |
| B change | new `pb_timeoff/models/timeoff_records.py` (`get_change_form`, `change_balance`, `search_change_people`, `_change_refusals`, `_change_room`, `_undo_end`) |
| A records | `timeoff_records.py` (`get_records_tab`, `_summary_numbers`, `_entries_all`, `download_records`, `_xlsx_book`, leave-year helpers) |
| C reports | new `pb_timeoff/models/timeoff_reports.py` (`get_reports`, `get_expiring_total`, `remind_carry`, `download_reports`) |
| client | new `static/src/js/timeoff_records.js` (`PbtoRecords`, `PbtoChange`, `PbtoReports`), `xml/timeoff_records.xml`, `scss/timeoff_records.scss`; `pb_timeoff.js/.xml` (six tabs, anchors, verbs `tab_records` / `tab_reports`, fourth quiet number, `no_cow` scope, panel opens on a kind); `timeoff_tabs.js/.xml` (A10 line, "taken away by HR" in card and cell title); `pbto_icons.js` (+4 Lucide) |
| A20 / A21 | `timeoff_calendar.py/.js/.xml/.scss`; new `views/hr_leave_read_only_views.xml`; `pb_hiring/models/shared_calendar.py` |
| employee pages | `pb_ess_workforce/models/ess_workforce.py` (tile), `views/portal_templates.xml` + `static/src/interactions/leave_form.js` ("Taken away by HR" step); `pb_leave_setup/models/ess_workforce.py` |
| A25 | `pb_holidays.py` (weekday / month through `format_date`), `pb_holidays.js/.xml` (month via luxon, weekdays and badges via `_t`) |
| words | `pb_timeoff/i18n/{vi_VN,id_ID}.po`, `pb_ess_workforce/i18n/{vi_VN,id_ID}.po` |
| Learn | `pb_learn/static/src/anchors.json`, `engine/screens.js`, `static/content/learn_content.json` (generated), `docs/tutorial_poc/author/data.js` |
| tests | new `pb_timeoff/tests/test_timeoff2_p5.py` (22), `pb_ess_workforce/tests/test_timeoff2_p5_ess.py` (1); `pb_hiring/tests/test_leave_month_seam.py` (+1) |

Versions: `pb_timeoff` 19.0.1.21.0, `pb_ess_workforce` 19.0.1.7.1, `pb_leave_setup` 19.0.1.3.5, `pb_hiring`
19.0.2.31.10, `pb_learn` 19.0.20.13.41. Three new assets listed in the manifest.

## How a correction counts everywhere (the thing that must not go wrong)

- **Stock**: `hr.employee._get_consumed_leaves` (the one override point every stock reader goes through — `get_allocation_data`,
  the request check `_check_validity`, the allocation's own `_compute_leaves`, the carry watch, the policy rollover and
  exit assessment) charges each correction AFTER the person's leave, to their allocations of that kind valid on the
  correction's date, in stock's own order (dated allocations by end date, then the ones without an end; accrual
  allocations never), as TAKEN (`leaves_taken`, `virtual_leaves_taken`, minus `remaining_leaves`,
  `virtual_remaining_leaves`). What cannot be charged becomes stock's own "excess" on the correction's date — the same
  structure stock uses for leave over the balance — so a request that needs those days is refused by stock with its own
  sentence, and a kind that allows going below zero subtracts it from what may still go negative.
- **Board**: `_pb_balance_numbers` subtracts `_pb_correction_live` = all corrections less the part stock charged to an
  allocation that has since run out (that part went with the allocation; `_pb_expired_parts` dropped it). Ledger:
  `given − taken − booked − corrected == left`.
- **My Leave / tile / panels**: the employee tile subtracts the same live corrections; `pb_leave_setup`'s tile reads
  `balance`; both request panels show a "Taken away by HR" step; the request check is stock's.
- **Invariants tested** (T4 below): board left == stock `remaining_leaves` today; a request over the corrected balance
  is refused (stock `ValidationError`) and one that fits passes; never more than is left ("Only 8 days are left to take
  away"; a waiting request keeps its day); a correction on days that later ran out is not counted twice (board 5 ==
  stock 5 after the allocation's end); undo restores board and stock; an hours kind converts; a kind allowing below
  zero is exact (stock's virtual remaining reaches exactly −2 at the limit and the next day is refused).
- **Refused kinds**: kinds with no balance ("not counted against a balance"); a person's kind that builds up through
  an **accrual plan** — the plan's build-up and carry-over read the same consumed numbers, so a correction could change
  what the plan adds; the override also never charges accrual allocations. Own balance ("Ask another time off officer").
  "Add days" on a kind whose days come from the person's leave policy points to the policy. Negative-allowed kinds are
  NOT refused (exact, tested).

## Deviations from the handover (with reasons)

1. **One table for both directions.** `pb.leave.correction` also records "Add days" (kind `add`, linked to the approved
   allocation) so the leave record and the Year summary can call those days "Changed by HR" without a new field on
   allocations. The stock override reads `remove` rows only.
2. **A correction is charged after the leave, not on its date among the leave.** Totals per allocation and the request
   check are the same; only which allocation a correction lands on can differ when several overlap (it lands on the
   earliest-ending one with room, stock's order).
3. **Corrections are counted as "taken" inside stock's numbers** (so Updates' "already used — it stays" and the policy
   jobs see them). Readers that need leave only subtract the per-allocation `pb_corrected` key (G44).
4. **Year summary arithmetic.** For the current leave year the columns are the balance's own split, so
   Carried in + Given + Changed by HR − Expired − Taken − Booked = Left, and Left equals Balances (tested on every
   fixture). "Given" counts every grant still in play this year (including an older grant with no end), "Taken" the
   leave counted against it. An earlier year shows that year's dated movements and "—" for Booked / Waiting / Left
   (a past year-end balance is stored nowhere). The switch reaches back three years.
5. **Leave year** = the year ending on the configured cut-off (`pb_timeoff.carry_cutoff`, 31 Dec by default) — the same
   date Reports and the Overview number use.
6. **Every entry's "Balance after"** is built from the dated rows of each person's whole record; the rare undated
   "Earlier changes" line (P1, needed 0 times on the seeded copy) shows only in the person panel.
7. **Undo** gives the days back with the end date of the allocations the correction was taken from (when they all end),
   so after that date the numbers are as if nothing happened.
8. **Event kinds** are told by the leave-policy category (maternity, paternity, miscarriage, adoption, bereavement,
   marriage, child's marriage, family death, household death, baptism, surrogacy); kinds without a policy category are
   all counted.
9. **Month by month** includes every approved leave (all kinds); the five figures and the department card count the
   counted kinds; "taken / booked" in the figures go by each request's first day (the ledger's rule), the months by the
   days counted.
10. **Money**: the annual kind per country is its leave-policy annual kind, else the country's first counted kind (the
    Balances main kind), named on each line; a country with contracts in two currencies gets one line per currency.
11. **"No break lately"** also leaves out people with a request still waiting (it is a plan); "No day off on record."
    when there has never been one.
12. **Remind** works on both lists (real loss and above the warning); the reminder log keeps `cap_days` = the kind's
    warning (0 when none).
13. **Holidays screen (A25)** also needed code changes, not only words: the month label came from the browser's locale,
    the weekdays and badges were English lists inside the template (G32), the server used `strftime` — now luxon / `_t` /
    `format_date` (English output unchanged).
14. **Person panel card and the Balances cell title** say "N taken away by HR" so the numbers add up on screen (seen
    missing in the walk).
15. **Every entry speed**: the shared builder reads requests and plain allocations as SQL tuples (G41): 2.7 s → 0.9 s.

## Tests

Local, `~/odoo19`, fresh copies of `sf_t2_base`, the P4 command and module list (`pb_timeoff`, `pb_leave_setup`,
`pb_ess_workforce`, `pb_mission`, `pb_wf_kit`, `pb_learn`, `pb_updates:TestUpdatesP4`, `pb_schedule:TestP2Sidebar`,
`biz_approval_workflow:TestPeople`, `pb_approval_config:{TestInboxScopes,TestInboxBulkBank,TestWdgapQf1Bulk}`,
`pb_hiring:{TestSharedCalendar,TestLeaveMonthSeam}`, `pb_workforce_setup`, `pb_hr_payroll_formula:TestEmployeeWorkTimezone`,
`pb_attendance_policy`, `pb_dashboard`, `pb_new_hire`, `pb_me_team`, `pb_shift_patterns`, `pb_time_hub`; all in `-u`).

| Run | Code | Result |
|---|---|---|
| before | P4 as released (`ea2d95c08` = `7d38a537e`'s modules, exported archive) | 1,496 tests: 32 failed, 14 errors — 45 names |
| after | P5 (`8db1849a7`, exported archive) | 1,524 tests: 32 failed, 14 errors — **exactly the same 45 names**; the 28 new tests all pass |
| final | the last code commit `934bca000` (Holidays screen language), the suites it can touch: `pb_timeoff`, `pb_dashboard`, `pb_new_hire`, `pb_me_team`, `pb_ess_workforce`, `pb_hiring:TestLeaveMonthSeam` | 642 tests: 10 failed, 12 errors — 21 names, every one of them in the 45 baseline names (the subset those suites hold); nothing new |

The 45 names (before = after) are P4's list (`TIMEOFF2_P4_REPORT.md`): P1's 40 plus `TestMyTeamPages.test_mt6_pages_for_a_manager`,
`TestMyTeamPages.test_mt6b_not_a_manager`, `TestNewHireStatic.test_s6_every_screen_sentence_is_in_the_template`,
`TestShiftPatterns.test_t2_four_teams_four_on_four_off`, `TestWelcomePage.test_v05_own_asks_states_and_finish`. The
December-only `TestHolidaysFacade.test_a_company_with_a_calendar_can_be_given_a_day` is among them (F11).

New tests (28): `pb_timeoff/tests/test_timeoff2_p5.py` (26), `pb_ess_workforce/tests/test_timeoff2_p5_ess.py` (1),
`pb_hiring/tests/test_leave_month_seam.py` `test_a_leave_opens_read_only_when_time_off_is_there` (1).

| # | Test | Result |
|---|---|---|
| T0 | silent upgrade (O8): released code → P5 | **Pass on both copies.** Fresh copy of `sf_t2_base` brought to the released code first (0 requests, 0 allocations, 3 holiday rows) and a copy of the kept seeded copy `tf2_p4_seed` (9,225 requests, 11,854 allocations, 5 holiday rows, 5,128 people): every `hr.leave` (id, state, days, write date, dates, person, kind), every allocation (id, state, days, write date, dates, person, kind, type), every holiday row (id, calendar, company, person, request, name, dates, type, write date) and the counts of messages, mails, notifications, tracking values, bus rows, activities and carry-log rows identical before and after (`diff`: no difference). `pb_leave_correction` exists and is empty. Run on the final code. |
| T1 | Year summary | Pass — `test_t1_year_summary_left_equals_balances` (Left == Balances for every fixture person; Carried in + Given + Changed − Expired − Taken − Booked == Left; "—" where no carry is marked; totals over all pages with page size 2), `test_t1_needs_a_country_and_earlier_year` |
| T2 | Every entry | Pass — `test_t2_every_entry_one_builder_newest_first_paged` (both the panel and Every entry call `_record_entries`; newest first; offset/limit; balance after), `test_t2_download_both_views` (two sheets; no "Odoo" in cells or properties) |
| T3 | Add days | Pass — `test_t3_add_days_as_the_real_user` (allocation created by the officer, approved, name = reason, notes name the officer, "Changed by HR: …" in the record), `test_t3_payroll_manager_without_the_holidays_group_is_refused`, `test_t3_own_balance_is_refused_with_a_sentence` |
| T4 | Take days away | Pass — `test_t4_board_equals_stock_everywhere_after_a_correction` (board, ledger, Balances tab, old board, person card and record, stock remaining and virtual remaining), `test_t4_a_request_over_the_corrected_balance_is_refused_like_taken_days`, `test_t4_never_more_than_is_left`, `test_t4_corrections_on_days_that_ran_out_are_not_counted_twice`, `test_t4_undo_restores_every_number`, `test_t4_hours_kind_converts`, `test_t4_negative_allowed_kind_is_exact`, `test_t4_refused_kinds`, `test_t4_the_row_is_never_edited_or_deleted`; `TestTimeoff2P5Ess.test_my_leave_and_the_form_follow_a_correction` (My Leave tile, kind card, the form's preview read from stock, "over", and the employee's own create refused) |
| T5 | Reports figures | Pass — `test_t5_reports_figures` (left == the balance sum; a leave across a month end split into both months; months total == kinds total; a real expiry listed "will run out on"; a warning-only kind listed apart "above the carry-over warning"; Overview's number == Reports'; event kind not counted; "No department" row), `test_t5_no_break_lately` (no day off since …, booked person out, joiner of 20 days out, under 4 days out), `test_t5_empty_scope` |
| T6 | Money | Pass — `test_t6_money_only_for_pay_viewers_and_never_summed_across_currencies` (no `money` key and no wage in the HR officer's payload; VND and SGD on separate lines; value = days × wage ÷ 22; divisor stated; people without a contract counted; the money sheet only in the pay viewer's download) |
| T7 | Remind | Pass — `test_t7_remind_once` (one carry-log row; the second press refused "already reminded"; the list then says "Reminded on …") |
| T8 | Access | Pass — `test_t8_access` (every new method refused to a plain user; another company's officer refused on change and remind; correction rows: officer and payroll manager read, another company reads none, plain user no access, payroll manager cannot create, nobody edits or deletes) |
| A20 | per department | Pass — `test_a20_too_many_off_is_per_department` (Ops 2 of 5 marked; Small 2 of 3 not; one person in scope: nothing) |
| A21 | read-only dialog | Pass — `test_a_leave_opens_read_only_when_time_off_is_there` (pb_hiring; the view's arch says `edit="0"`); `pb_hiring:TestSharedCalendar` same as before |
| A10 | no Country of Work | Pass — `test_a10_people_with_no_country_of_work` |
| T9 | foreign suites | Pass — every suite of the run above (P1 T10 pins, `pb_leave_setup` balances, `pb_updates:TestUpdatesP4`, `pb_ess_workforce`, carry watch, P4's T9 list): same names failing before and after |
| T10 | translations | Pass — `test_t10_new_words_in_both_languages`, `test_t10_no_tenant_name_and_no_odoo_in_new_files`; every template term and `_t()` / `_()` of the new and changed files has a vi + id entry with its code kind (checked with Odoo's own extractor); `PoFileReader` parses all four files (pb_timeoff vi 978 / id 948 rows; pb_ess_workforce vi 354 / id 46); `msgfmt --check-format` reports the same two old duplicate msgids per pb_timeoff file before and after (G12), nothing new; no msgstr says "Odoo". **Part E sweep:** pb_timeoff msgids with a translation vi 641 → 845, id 550 → 824; TIME OFF / Holidays / request-drawer strings with Vietnamese but no Indonesian **68 → 0**; Holidays screen strings with neither: 28 + 11 found in the walk → 0 |
| T11 | Learn | Pass — `pb_learn` suites as before (anchor registry with the two new reserved anchors; same failing names as before, none about Time Off); `gen_learn_data.py --check` clean; `pb_learn/i18n/vi_VN.po` unchanged by the generator (md5 equal) |
| T12 | speed | Pass — below |
| T13 | browser | Pass with limits — below |

### T12 speed (copy of the seeded copy: 4,520 people in Vietnam, 307 Indonesia, 301 Singapore; ~10,100 Vietnam annual-leave entries; warm, ORM cache cleared, best of 3)

| Call (Vietnam unless said) | Time | Queries |
|---|---|---|
| Leave records › Year summary, page 1 / page 3 | **0.81 s** / 0.95 s | 34 |
| Leave records › Every entry, page 1 (10,125 entries) | **0.91 s** (2.68 s before the SQL builder, G41) | 28 |
| Reports Vietnam / All (5,128 people) / Indonesia | **1.14 s** / 1.45 s / 0.20 s | 74 / 91 / 41 |
| Overview's fourth number | 0.54 s (read after the board) | 25 |
| By person (with the A20 grouping) | 0.30 s | 97 |
| `get_scope` (with the A10 counts) | 0.12 s | 25 |
| download: Leave records (4,520 rows + 10,000 entries) / Reports (7 sheets) | 5.6 s / 1.1 s | — |

### T13 browser (headless Chrome via Playwright, G18; copy `tf2_p5_seed` of the seeded copy, upgraded to P5; walk logins made on the copy only: an administrator who sees pay, an HR officer without pay rights, the Vietnam and Indonesia employees)

Seen on screen, desktop 1,440 px unless said, console clean on every screen:
- Six tabs "Overview · Balances · Leave calendar · Holiday calendar · Leave records · Reports"; Overview's fourth number
  "4 · Days that will expire by 31 Dec 2026" in amber; pressing it opens Reports.
- Leave records on "All" → the chooser ("Choose a country of work first. A leave record is kept per kind of leave…");
  Vietnam → head "Leave records 2026 · kind · Year summary / Every entry · ‹ 2026 › · Change a balance · Download",
  sub-line, 4,520 rows with the totals row; Every entry newest first ("31 Dec 2026 … Waiting for approval · … (3)"),
  "Entries 1–80 of 10,121"; previous year 2025; back to Year summary. (A first build crashed on switching back to Year
  summary — the table read the new view before its rows arrived; fixed by drawing what the server sent; the stale
  bundle then needed a purge AND a restart, G39.)
- Change a balance: person picked by typing and Enter, "Left now 11 → after 10"; 40 days → "Only 11 days are left to
  take away." and Save disabled; 2 days saved → "Balance correction saved."; the row shows Changed by HR −2 and Left 9;
  the person panel's record ends "Balance correction: DEMO walk correction · −2 · 12 · TF2 Walk" then the booked leave
  → 9; the card "9 left of 14 · 0 taken · 3 booked · 2 taken away by HR"; Balances' cell title "… left 1.5 · 13 taken
  away by HR" after a later 11-day correction; Undo from the form → "Correction undone. The days are back." → Left 11;
  Add days 1.5 → "Days added." → Changed by HR +1.5, Left 12.5. Escape closes the drawer.
- Refused when over, after the 11-day correction (1.5 left): HR "Apply for" 11–13 Jan 2027 → "-1.5 days left after this
  request … 1.5 days more than DEMO Seed VN 3860 has.", File leave disabled; the employee's own form (`/my/work/leave`)
  → kind card "1.5 days left", the panel "1.5 days more than you have. Shorten the dates, or ask HR about unpaid
  leave.", Send disabled. (The "Taken away by HR" step was added after this walk and checked by the HTTP-free test.)
- Reports as the administrator: five figures, the six cards; by department with numbers printed under each bar; twelve
  month columns with their numbers; the money card with values in two currencies on separate lines ("12 days … across
  1 person · S$ 1,636.36", "30 days … across 2 people · 27,272,727 ₫", "Vietnam: 4,507 people without a contract are not
  included.", "A day is valued at monthly pay ÷ 22."); "Days to use before the cut-off" with a real expiry ("18 days …
  left. 4 will run out on 31 Dec 2026 if not used.") and the "Above the carry-over warning" list; Remind → "Reminder
  sent to …" and the button became a disabled "Reminded on 9 Dec 2026"; Download → `leave-reports-vn-2026-….xlsx`;
  "No break lately" empty state; a search with no match → "Nobody matches · Change the filters above. · Clear the
  filters".
- Reports as the HR officer without pay rights: the same figures, five cards, NO money card; their Leave records shows
  "Change a balance" (they hold the time off officer group).
- Phone 390 px: Leave records, the change drawer (full width) and Reports — the page is 390 / 390 wide, never scrolls
  sideways; the drawer closes with Escape.
- A20: Leave calendar › By person, search "DEMO P1 Huong" → amber "2!" cells, title "2 people off. Too many from one
  team: DEMO Product: 2 of 8 off"; in Vietnamese "5 người nghỉ. Quá nhiều người cùng một nhóm: DEMO People: 3 trên 10
  người nghỉ". (With a whole country in scope no department of ~900 reaches a quarter on the copy.)
- A21: Calendar › Leave calendar as the Vietnam employee → a name opens the request with no footer buttons (no Save,
  no Discard).
- P3 carried: pressing Approve on a request routed to someone else, as the HR officer → the toast "This request is
  waiting for DEMO approver, not for you."; By person in Vietnamese (overlay dismissed).
- A26 (what P4 could not see): the catch-up review with "1 of them is in a pay period that is already closed. · Add it
  anyway" and "DEMO TF5 extra day · Mon 4 Jan 2027 · Cannot be added yet … (DEMO Seed VN 0430): the system will not
  accept this change until that request or its balance is fixed."; a holiday remove finishing (58 s on this copy,
  "Taken off the calendar.", the column then empty); Indonesian: tabs "Ringkasan · Saldo · Kalender cuti · Kalender hari
  libur · Catatan cuti · Laporan", the quiet numbers, Leave records and Reports, the Holiday calendar's catch-up line,
  the Holidays screen ("Desember 2026", "Sen, Sel, Rab …", "Berikutnya: … pada 18 Des 2026 — 9 hari lagi" — the month,
  weekdays and date were English before the fix in `934bca000`); Vietnamese Leave records and Reports.

Not seen on screen: the home card's "Next:" line (`/my` on this copy draws other cards — as in P4; `next_one` is covered
by P4's T5); the Workforce set-up step-5 toast (not reached in the time); a payroll manager WITHOUT the time off group
on screen (the button is hidden by the same flag the test checks); the Leave records download in the browser (the Reports
one was; the records workbook is checked by T2); "too many off" with a whole country in scope (never reached on the
copy, see A20).

## Open questions for the architect

1. Corrections are refused on accrual-plan kinds (see "Refused kinds"). Keep, or design a plan-aware correction later?
2. Earlier leave years show movements only (no "Left"). Enough?
3. The Every entry "Balance after" leaves out the rare undated "Earlier changes" line (shown in the person panel only).
4. Indonesian on the employee's own pages (`pb_ess_workforce` id_ID: 46 entries) is older debt outside this phase.
5. Downloads of Leave records for a whole 4,500-person country take ~5.6 s (two sheets, 14,500 rows) — acceptable, or
   should it run in the background?
6. Owner decisions are listed in plain words in `TIMEOFF2_CLOSEOUT.md` §5.

