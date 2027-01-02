# Employee holiday privacy and Workforce fixes · A4 and B1–B11

**A4 and the remaining B10 changes are implemented locally.** The practice copy and Chrome checks are still due. No commit, push, deployment, application start or database access.

| Module | Local version |
|---|---|
| `pb_timeoff` | 19.0.1.26.6 |
| `pb_mission` (Workforce shell and Needs you) | 19.0.1.14.6 |
| `pb_wf_kit` | 19.0.1.7.2 |
| `pb_filter_kit` | 19.0.1.5.3 |
| `pb_close` | 19.0.1.4.2 |

## A4 · Employee holiday privacy

**Cause.** In the starting revision, `pb_timeoff/models/pb_holidays.py:676–702` put the employee’s column first but kept the other companies and countries. Lines 705–741 could fall back to a company calendar. The home count, subtitle and page used these results in `controllers/portal.py:36,58,77`. The staff year reader at `models/pb_holidays.py:223` lacked a staff check. The import screen at `models/holiday_journey.py:83` relied on access to the underlying records. The separate Leave calendar could show a shared holiday without a verified calendar at `models/leave_calendar_mine.py:267,350`. The home card and page at `views/portal_holidays.xml:64,91–96,148` also had English text or partial sentences without matching translations.

**Change.** The employee reader starts empty. It requires one active employee linked to the signed-in account in the current allowed company, with an active work calendar on the current assignment. It ignores any assignment selected in the request. Only that calendar and holidays shared within that company count. No match or failed lookup gives no dates, no next holiday and a zero home count. The page never loads the staff comparison. Portal accounts cannot call the staff year or import readers. The existing staff comparison and editing permissions are unchanged.

The Leave calendar checks the same match before showing a holiday name. Its approved leave list is unchanged. The holiday page uses the selected page language for dates, headings, the next holiday, multi-day labels and empty states. The home card has matching translations. Holiday names entered by staff stay as recorded. The page uses one wrapping column and a visible keyboard focus outline.

**Tests added in `pb_timeoff/tests/`.** `test_timeoff2_p4.py:353` checks every returned column for two companies, two countries and separate shifts in one country. The following tests cover a real portal role, a previous assignment, shared days, staff-only readers, lookup failure, no linked employee, no calendar, a multi-day holiday and the first holiday next year. The language check in the same file verifies the view and code references and placeholders in both languages. `test_portal3_leave_calendar.py:299,360` checks the Leave calendar, returned page HTML and home counter. The language check passed locally. The tests that need accounts and records still need the practice copy.

**Check on the practice copy.** Use English, Vietnamese and Indonesian at 390 × 844 and 1280 × 720. As each of two employees on different work calendars, open **My Payobook → More → Public holidays** and `/my/holidays` directly. Include another company, another shift in the same country, a shared company holiday and a private absence. Check the home count and next holiday, the page source, the year links and **More → Leave calendar**. Switch to an empty year and a year with the next local holiday. Confirm the date labels and the full holiday name fit. Repeat without an employee link and without a work calendar. Neither account should see any holiday. As an authorised staff member, confirm **Workforce → Time Off → Holiday calendar** still compares companies.

## B1–B11 · How to check the screens

Use a practice HR officer with access to Time Off. For Close, use an officer with attendance manager or payroll manager rights. For the approval buttons, sign in as the person allowed to decide that request. The Workforce approval permissions are unchanged.

Repeat the checks below in English, Vietnamese and Indonesian at 1280 × 720, 1440 × 900 and 1024 × 768. Also check 390 × 844 for wrapping, keyboard focus and the last reachable action. The locations below use these two paths.

- **Queue** means Workforce → Time Off → Overview → Approval queue. Open Filters and Needs you together.
- **Close** means Workforce → Close. Choose a previous week with at least one open issue. Also use a week without issues and a locked week.

Source locations in the cause column refer to the starting revision. JavaScript, template and style paths are relative to the named module’s `static/src/` directory.

| Fault | Cause | Change and local test | Check on the practice copy |
|---|---|---|---|
| B1 | In Time Off, `scss/timeoff_holidays.scss:139` kept 300 px for holidays based on the browser width. `scss/pb_timeoff.scss:116–124` let the text shrink to zero. `scss/timeoff_apply.scss:141` cut off balances. | The overview now measures its own width. Holidays move below the queue under 1160 px. At 730 px or less the open desktop filters go above the list. The phone drawer stays in place. Card details, balances and actions wrap. Checked the width rules and card structure in source. | Queue. Use a long name, a date range, a balance and another person away. Read all values with both panels open, then close each panel. |
| B2 | `pb_timeoff/static/src/xml/pb_timeoff.xml:223–224` printed both stored dates and a single letter for days. | Local dates show once for one day. Ranges keep both years. Duration uses full words and local decimals. The two date tests use the bundled date library and the language files. | Queue. Compare a half day, one day, two days and a request across New Year. Look for “1 hari” and “1 ngày”. |
| B3 | `pb_timeoff/static/src/xml/pb_timeoff.xml:262–267` had icons and hover titles only. | Added visible Approve and Refuse text and a focus outline. Checked both button labels in the template and both language files. | Queue. Tab to each button. Check Approve on one request and Refuse on another, including the reason box. |
| B4 | The shared strip in `pb_filter_kit/static/src/scss/filter_kit.scss:101–107` scrolled on one line and faded the last tab. | Only the queue overrides that style. Its tabs wrap without a fade. Checked the scoped rules and the translated tab name. | Queue. Select Approved this month, read the full label and count, and switch back to waiting requests. |
| B5 | `pb_timeoff/static/src/js/pb_timeoff.js:614–617` ignored the returned state. `pb_timeoff/models/pb_timeoff.py:816` gave no next step. | Only a final approval says “Leave approved.” The notice names the second approval or a readable active step. If the name is private, it says another approval is pending. Tested five notice outcomes and five step lookups, including denied access. Extended the existing two-step practice test. | Queue. Approve a two-step request once, reopen it and confirm it is waiting. Finish it as the next approver. Repeat with a named route and a single approval. |
| B6 | `pb_mission/static/src/xml/pb_dock.xml:76–91` treated no direct reports as an empty inbox. | Both empty messages now require no cards, no outstanding total and no workflow tasks. Tested a card, a count, a task, loading, failure and a genuinely empty panel. | Open Needs you from Close as an officer without direct reports who has a waiting approval. Check again after the last item is cleared. |
| B7 | `pb_mission/static/src/xml/pb_close_lens.xml:57–65` kept the summary outside the scrolling body. | The summary now scrolls in the first row above the table and payroll panel. Checked that all three share the same scroll area and ran the existing scroll checks. | Close. Scroll down and back up with a long list. Confirm both column headings and the last action remain reachable. |
| B8 | `pb_mission/static/src/xml/pb_close_lens.xml:154` treated an empty page as a clean week. | The clean message requires zero flags for the week and no department or name restriction. An empty selection gets its own message. Tested hidden flags, zero flags, a search and a department. | Close. On a week with only open issues select Reviewed. Check the empty selection, clear filters and confirm the issues return. Then check the week without flags. |
| B9 | `pb_mission/i18n/vi_VN.po:226–233,380,710,764` and labels from `pb_close/models/close.py:117–122,741–751` used literal wording for clock times, limits and locking. | Reviewed the Vietnamese shell, dock and Close terms. The screen now uses “Chốt kỳ”, “Chốt tuần”, “Thiếu giờ chấm công”, “mức cho phép” and “chưa khóa”. Checked source references, placeholders and the known issue types. | Close in Vietnamese. Compare the rail, week title, missing clock times, weekly limits, checklist, review dialog and locked week. |
| B10 | `pb_mission/i18n/id_ID.po:16–46` covered only five terms. `xml/pb_close_lens.xml:43` built English titles. `pb_close/models/close.py:751` used a combined singular and plural. Some Time Off entries lacked the queue source reference. | Added Indonesian shell, dock and Close text. Repaired queue references. Day titles, open days and exceptions use translated phrases. Tested one and several days, future days, both titles, overtime counts and both catalogs. The shared controls and pending counts are covered below. | Queue and Close in Indonesian. Check the rail, tabs, empty states, issue reasons, day hover titles, review, handoff, lock and reopen. Compare one open day with seven. |
| B11 | `pb_mission/static/src/scss/pb_close_lens.scss:151,246,306` clipped a table with fixed-width bars and actions forced onto one line. | Gave the flags table predictable column widths. Buttons wrap and stack, and the payroll panel moves below on narrow screens. Checked that these rules target the flags table separately from added tables. | Close. With Needs you open, read and select Approve as-is on an open row. Check the dialog and Cancel. Repeat with a long name and a translated reason. |

## B10 · Shared translations and pending requests

| Cause in the starting revision | Change and test | Check on the practice copy |
|---|---|---|
| `pb_wf_kit/static/src/xml/wf_kit.xml:9–31` supplied the week and department controls without an Indonesian catalogue. | Added the catalogue and corrected Vietnamese search and timekeeping terms. Matched the labels, titles and search text to their sources. | On Close, use Previous week, Next week, Today and All departments. In Indonesian check “Minggu sebelumnya” and “Minggu berikutnya”. |
| `pb_filter_kit/static/src/xml/filter_kit.xml:16,54,76,197–201` supplied shared controls missing from the Indonesian file. Five Vietnamese date filters had duplicate entries. | Completed the Indonesian entries and combined the duplicate Vietnamese entries, retaining both sets of code references. Checked source matches and both catalogues. | On the Queue, open Filters, change a date, save a view, switch views and clear the filters. Check “Filter”, “Tampilan” and “Simpan tampilan”. |
| `pb_close/models/close.py:740–745` returned pending overtime and correction counts as single sentences with bracketed endings. The Vietnamese catalogue also used the wrong meaning for clock times and weekly limits. | Added separate singular and plural sentences at the source, retained the completed messages, added Indonesian and corrected Vietnamese. `pb_close/tests/test_close.py:365` covers zero, one and several requests, with different counts for each type. | On Close, compare zero, one and several pending requests of each type. Check the counts, completed marks, shift issues and reopening messages in all three languages. |

Use the officer roles and widths above for these checks.

## Checks completed here

- Seven JavaScript tests passed with `node --test pb_mission/tests/weekly_close.test.mjs pb_timeoff/tests/approval_queue.test.mjs`.
- 62 source checks passed in an isolated local test harness. These included 46 Workforce checks, 10 holiday checks, three Leave calendar checks and three calendar language and wording checks.
- Five isolated checks passed on the approval step helper using sample records. The added real two-step test in `pb_timeoff/tests/test_timeoff2_p2.py` still needs the practice copy.
- With sample records, the actual employee reader and home card methods returned only the expected calendar, shared holidays and next-year result. Nine unsafe account or calendar cases returned no holiday data. The staff reader refused a portal account. The Close count sentences passed for zero, one and several in all three languages. These checks used stand-ins for the database and the application.
- All ten language files passed `msgfmt --check`. The earlier screen checks matched 154 Workforce terms and 176 Time Off terms per language. The follow-up checked 19 employee holiday text references per language. The shared catalogues now contain 55 Workforce control entries, 190 filter entries and 117 Close entries in each language. The source checks found no missing text or mismatched placeholders for the targeted controls and messages.
- Checked changed source for unwanted branding. JavaScript syntax, Python parsing, XML parsing and `git diff --check` passed.
- No screenshots or image files were created.

## Still unverified

The coordinating session owns the [practice copy and Chrome checks](HVFIX_B_NEEDS.md). No live screens were measured here. The style build, actual widths, scrolling, keyboard focus, colour contrast, saved approval states, permission checks and loaded translations still need that run. The width expectations above come from the source rules.
