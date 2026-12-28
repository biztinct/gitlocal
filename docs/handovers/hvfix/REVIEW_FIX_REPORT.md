# HVFIX review fixes

All seven fixes are in the local `hvfix-all` worktree. They passed the offline checks below. The coordinator still needs to check the application, database and Chrome on a practice copy. No commit, push, deployment, service start or database change was made. No screenshots or PNG files were created.

## Fixes and tests

### 1.1 · Employee dates

In `pb_me_portal/models/pb_me_home.py`, `_page_day` and `fmt_date` convert a UTC timestamp to the reader's time zone before taking its date. A calendar date keeps its original day. Leave titles use the same rule when there is no requested date. `_my_requests_rows` no longer turns a date into midnight. `get_my_requests` converts all sources to local days before sorting, including rows supplied by other modules. In `pb_me_portal/controllers/portal.py`, `portal_my_requests` uses that day for the month heading.

Extended `test_page_dates` and added `test_requests_sort_plain_days_and_utc_times_by_local_day` in `pb_me_portal/tests/test_me_home.py`. Both passed with a stand-in formatter and real time zone data. At 23:30 UTC on 7 January 2027, Vietnam shows 8 January. A plain 7 January stays on the 7th in Vietnam and Los Angeles. The month test puts a late 31 January request under February.

**Practice check.** Run both tests and the My Requests ordering and login tests in `test_my_requests.py`. As an employee, check **Ask HR**, **My Requests**, **Letters** and **Privacy**. Compare asked, closed, issued, published and answered dates near midnight. Check the month heading, order and plain dates after changing languages.

### 1.2 · Next holiday on staff Home

In `pb_dashboard/models/home_data.py`, `_home_upcoming` reads the current company's holiday column through the end of next year for internal users only. It no longer relies on an employee link. The employee Home card still calls `next_one` and needs a verified work calendar.

Added `test_upcoming_without_employee_and_portal_with_own_calendar` in `pb_timeoff/tests/test_timeoff2_p4.py`. Three offline checks passed for staff without an employee, switching companies and excluding portal users from the staff lookup. Run the new test with Dashboard installed and run `test_08_upcoming` on the practice database.

**Chrome check.** As an internal HR officer without an employee record, open **Home → Upcoming**. Switch companies with different holidays and check each name and date. As a portal employee, check that a holiday on another shift never replaces the next holiday on the employee's own calendar.

### 1.3 · Company contributions and back pay

In `pb_payruns/models/pb_payruns.py`, `_company_contributions` checks only which currencies occur and whether an eligible contribution line exists. `_board_cards` reads `run.pb_total_employer_cost`, which includes signed corrections. No line still hides the amount. A real zero is shown. Mixed currencies still suppress a single total.

Extended `test_board_contributions_need_a_line_and_one_currency` and added `test_board_keeps_signed_backpay_contribution` in `pb_payruns/tests/test_run_screen.py`. Six offline cases passed using sample query results. Run both tests with the formula engine and `pb_retro` installed. The database query and stored calculation still need that run.

**Chrome check.** As Payroll Officer, open **Payroll → Runs → The money → Open the full run**. For a sample contribution of 250 and a correction of −40 in the same currency, expect 210 on the board and full run. Compare the person panel, classic form and Home. Repeat with no line, zero, a breakdown, a cancelled slip and two currencies.

### 2.1 · Employee working for a different company

In `pb_timeoff/models/pb_holidays.py`, `_own_calendar` prefers the signed-in user's active employee in the current company. If there is none, it accepts exactly one active employee across companies. It uses that employee's company and current work calendar. Missing, ambiguous or invalid matches return no calendar. The staff calendar list is never used as a fallback.

Added `test_holiday_portal_only_employee_in_another_company` in `pb_timeoff/tests/test_timeoff2_p4.py`. Twelve offline ownership checks passed with sample records, including unrelated users, inactive records, competing links and a calendar from the wrong company. Run the new test and the existing employee holiday and Leave calendar tests with real permissions.

**Chrome check.** As a portal employee with a single job in company B on company A's site, compare Home, **More → Public holidays** and **Leave calendar**. Only the assigned calendar and shared days in B should appear. Check an empty year, next year and an account without a calendar. Add a current-company link on the practice copy and verify it takes priority.

### 2.2 · Ask PayAI

In `pb_learn/static/src/coach/coach.scss`, both the top bar and full-screen row now target the launcher button directly and set its label display. These rules take priority over the later Desk rules. Source checks passed for both locations and the label at the width change. The 140 existing checks in `pb_learn/tests/js/calm.test.mjs` passed, including the move into the top bar. The stylesheet build and rendered result need the practice app.

**Chrome check.** Repeat with Desk on and off. Try the top bar, enter full screen without it, then return. Look for exactly one button. Above 1100 px the closed button should be 36 px high, with an icon, full label and 10 px side padding. At 1100 px and below expect a 36 × 36 px icon with its accessible name and tooltip. Neither location should show the old 52 px button. Check 1101 and 1100 px as well as the sizes below. Open and close by keyboard and pointer. Check the focus ring and the close control. Scroll to **Refuse** in a practice pay approval, the last payslip example in **People → Add employee → step 3** and the last action in **Workforce → Time Off → Approval queue**. Each must remain visible and usable. Do not refuse a real request.

### 2.3 · Pay run translations

Checked all 603 distinct terms in `pb_payruns/models/pb_payruns.py`, both `payrun_screen` and `payruns` JavaScript and XML files, plus all seven in `pb_pay/controllers/portal.py`. Both languages passed the source reference, language marker, replacement field and non-empty translation checks. The My Pay controller already had complete coverage, so `pb_pay` is unchanged.

Updated `pb_payruns/i18n/id_ID.po` and `vi_VN.po`. The three named labels already had Vietnamese entries. The Indonesian entries were missing. Also fixed references for reused terms. In `payrun_screen.js` and its XML, `selectLabel` and `payslipLabel` now translate the two spoken labels with the person's name. In `payruns.js`, `keys` translates the space bar. The new name check and all ten previous board checks passed in `pb_payruns/tests/js/board.test.mjs`.

**Other files, left unchanged.** These are distinct missing or empty terms found offline outside the six files, by language.

| Module | Vietnamese | Indonesian |
|---|---:|---:|
| Pay runs | 15 | 202 |
| My Pay | 0 | 0 |

The count combines both catalogues, the My Pay export template, literal translation calls and screen text. Pay runs has 1 Vietnamese and 188 Indonesian gaps in the catalogue and code comparison. Another 14 pieces of text are absent from both catalogues, comprising four field labels or help texts, five form attributes and five warning fragments. A fresh database export may group adjacent text differently. Shared words, key names and valid translations identical to the source count as present. This count does not measure translation quality.

**Chrome check.** Reload translations and assets. As Payroll Officer in Indonesian and Vietnamese, check **Payroll → Runs**, keyboard help, the drawer and **Open the full run**. Check **Total cost**, **What the company pays on top**, **Take-home shown**, filters, totals, approval steps, confirmations, person selection and the payslip panel's accessible name. Check **My Pay** as an employee with and without a contract. Compare English after switching back.

### 2.4 · Weekly Close

In `pb_mission/static/src/js/pb_close_lens.js`, `isFiltered` includes department and search. `departmentOnly` selects the new message in `static/src/xml/pb_close_lens.xml`. Both language files include it. `clearFilters` clears the shared department and search, resets the local filters and returns to page one while keeping the week. The existing change listener reloads the view once.

All five checks in `pb_mission/tests/weekly_close.test.mjs` passed, including the new clear and reload check. As an attendance or payroll manager in **Workforce → Weekly Close**, choose an empty department in a week with flags elsewhere. Expect **No flags in this department** and **Clear filters**. Add a search or review filter and expect the general no-match message. Clear the filters and confirm the original week and its flags return. Also try a genuinely empty week.

## Verification limits

- 156 JavaScript checks and 45 file-based Python tests passed. The Python tests ran in a standalone runner. The separate date, holiday and contribution checks used stand-ins for application services or records. The My Pay menu-link test needs the database to resolve its links.
- Python compilation passed for all six changed modules. Both changed XML files parsed. JavaScript syntax, all four changed catalogues with `msgfmt -c`, duplicate and fuzzy entry checks, the visible branding scan and `git diff --check` passed.
- No browser measurements were taken. On the practice copy use the same examples in English, Vietnamese and Indonesian at 1440, 1280, 768 and 390 px. Check loaded and empty screens, loading and error messages, text fit, focus, hover, contrast and scrolling to the last control. Compare with the existing Payobook screens.
- Patch versions are `pb_dashboard` 19.0.2.3.5, `pb_learn` 19.0.20.13.63, `pb_me_portal` 19.0.3.12.4, `pb_mission` 19.0.1.14.7, `pb_payruns` 19.0.3.6.6 and `pb_timeoff` 19.0.1.26.7.
