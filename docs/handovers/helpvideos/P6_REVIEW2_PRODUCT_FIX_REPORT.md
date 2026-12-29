# Help videos · Second review of product screens

28 December 2026 · `helpvideos` · starting revision `e01565cef`

All 12 required items and 4 smaller items have changes in the product code. None were skipped. **The practice upgrade and Chrome review are still open.** No commit, push or deployment was made. The video tools were left alone.

## What changed and what to check on screen

“Fixed” below means the change is in the working files. The last column gives the acceptance check for the operator.

| Item | Result | Check on the practice copy |
| --- | --- | --- |
| P1 | **Fixed.** Time Off tells **Needs you** to fetch its count and list after approval, refusal and successful bulk decisions. An older response cannot put a request back. | Start with two requests. Approve one, then refuse the other. Expect 2 → 1 → 0 without reloading. Check that the old buttons disappear. Repeat with a slow refresh, a second approver and a bulk action with one failure. A failed request must stay available. |
| P2 | **Fixed.** The employee website supplies the sign-in hints and button. The default Vietnamese footer link now reads **Pháp lý**. | Sign out. Open **Sign in** through the Vietnamese and Indonesian language links. Check **Nhập email của bạn**, **Nhập mật khẩu của bạn**, **Masukkan email Anda**, **Masukkan kata sandi Anda** and **Masuk**. Check the Vietnamese footer text and destination. Try signing in. |
| P3 | **Fixed.** Seven standard overtime names use the employee's language. A renamed or custom rule keeps its own name. The badge stays on one line and keeps sentence case. | Check a weekday overtime request in all three languages at 390 px. Expect **Waiting for approval** in English. Swipe across the wider table to the final column. Check a renamed rule too. |
| P4 | **Fixed.** Submitted clock corrections show **Terkirim** or **Đã gửi**. | Submit a correction, reopen the week and check the status and capital letters in both languages. |
| P5 | **Fixed.** Ask HR explains the limit of three files at 10 MB each in all three languages. Indonesian uses HR consistently and fixes the open filter, answer count, dates, reply notice and closing question. | Open a question with an HR reply from two days ago. Check **Terbuka**, **1 sudah dijawab**, **2 hari yang lalu**, **HR sudah menjawab** and **Sudah teratasi dengan cara lain?** Open the attachment picker and check **Maksimal 3 file, masing-masing hingga 10 MB**. |
| P6 | **Fixed.** My Leave uses **dan ajukan lagi**, **Waiting for approval** and **Tính nửa ngày**. | Open **Pengajuan saya**, review a pending request and preview half a day in Vietnamese. Compare the English status with **Requests**. |
| P7 | **Fixed.** The shared employee header lets long titles shrink and wrap. It reserves room for the controls. | At 390 px check Ask HR, My Timesheet, payslip details, policies, clock and holidays in all three languages. Read the full titles and open the language menu and bell. Check the back button too. |
| P8 | **Fixed.** Phone timesheets show a short date and the action or requested times above the hours. **Request a fix** opens the form with that eligible day selected. Home links use the Monday of the flagged day. | Open **1 day missing** from Home, including the single reminder. Check the week across a Sunday or year boundary. Tap a later eligible date, submit a correction and reopen it. At 390 px check the full link, date and overnight range including **+1**. |
| P9 | **Fixed.** The clock, correction pickers, requested times, shifts and saved offline times use 24 hours in Vietnamese and Indonesian. The employee's time zone is unchanged. | Check midnight, noon, 5 pm and an overnight shift. Expect **17:00** in Vietnamese, **pukul 17.00** and **Terakhir absen pulang** in Indonesian, and AM/PM in English. Save and reopen a correction. Test an invalid time and a saved offline clock entry. |
| P10 | **Fixed.** Leave balances, used and pending amounts, lengths and previews use local decimal marks. Vietnamese pay run totals use a comma. The calculation is unchanged. | Check **9**, **29,5** and **0,25** in Vietnamese and Indonesian. Change the dates in the form. Compare the Vietnamese pay run board, card and open run for **₫50,2 triệu**. Check English still uses a point. |
| P11 | **Fixed.** Indonesian uses **Lembar waktu**, **atasan**, **sif**, **Tarif** and **Aktual**. The company news feed uses **Papan informasi** and the addresses tile uses **Alamat**. | Follow the phone guide through **More**, the news feed and addresses. Compare Home, timesheet, corrections, overtime, shifts and the offline clock. |
| P12 | **Fixed.** Vietnamese payslips use **Lương thực nhận** and explain how to download the PDF. Home uses a short name. The tab and heading use **Đơn của tôi**. The calendar uses **T2 T3 T4 T5 T6 T7 CN**. | Compare a payslip card and detail, open the PDF, check the greeting with both name orders, then compare Requests and both calendar layouts. |
| S1 | **Fixed.** The amount heading aligns right. The Home reply subtitle has two lines. The guide logo keeps its proportions, **Off** stays together and the clock caption has more room. | At 390 px compare the heading with the amounts. Check a long reply, a wide logo, the guide status and the round button before and after clocking in. |
| S2 | **Fixed.** Public holidays puts the heading below the small label and names the holiday count. The leave document form adds space above **Add it**. | Compare companies with zero and one holiday. Open a leave request and check the gap above the upload button. |
| S3 | **Fixed.** The panel reads the leave type in the approver's language. Add employee uses **Bằng tiếng Việt**, **Việt Nam** and **Chế độ lương**. Pay runs use **kỳ lương**. The review mentions a link only for email sign-in with an address. The English action says **Apply for leave**. **Input changes** has more space. | Submit in English and approve in Vietnamese. With a translated leave type, expect **Nghỉ ốm** on both surfaces. Compare Add employee with email sign-in and with no welcome link. Check the contract language, country, pay scheme and pay run. Inspect the English action and the pay run panel border. |
| S4 | **Fixed.** The first tax column stays in place. | At 390 px scroll to the last tax column. Match the highlighted amount to its month, then scroll back. |

### Decisions to verify

- Home uses the public display name. If the first word is a common Vietnamese family name in the existing list, the greeting uses the last word. Otherwise it uses the first. Unlisted surnames and compound given names can be ambiguous. No private HR name is read.
- The missing-day count still covers the week Home checks. The link now carries the week of the first flagged date. It does not search older weeks for additional gaps.
- The approval panel uses the same leave type translation as the main card. A customer-defined type needs a Vietnamese name to show one.

## Stored translations

Six modules have a new `post-migrate.py` in the version folder listed below. Five scripts check 48 specific translations against the previous wording. They skip inactive languages, missing records and customer edits. The website script checks the default footer separately. New installations also run that footer check when Vietnamese is active. No full translation reload is used.

| Module | Stored wording covered |
| --- | --- |
| `pb_ask_hr` | 11 entries for attachments, replies, filters and question wording |
| `pb_ess_workforce` | 17 entries for leave, shifts, clock, timesheet and overtime |
| `pb_me_portal` | 5 entries including older PDF text in both languages, net pay, the news feed and alerts |
| `pb_me_portal_comm` | 2 entries for the company news feed |
| `pb_payruns` | 13 entries for Vietnamese payroll wording |
| `pb_me_portal_website` | Only the default **Legal** link still translated as **Hợp pháp** |

The remaining changes use new terms, translations read directly from code, or layout and behaviour changes. They need no further stored wording updates.

## Tests and operator handover

### Local checks completed

- 65 JavaScript tests passed. These include the delayed approval refresh, approval actions, leave numbers, pay run amounts, phone header and offline clock.
- 9 Python screen wording tests passed across employee workforce and the approvals panel.
- Python, JavaScript and XML syntax checks passed. All 14 changed translation files and the new hire translation template compiled. The local review checked 261 added or changed translations, replacement fields and markup. The sign-in selectors each matched once against the base form.
- Simulated upgrades checked 48 exact replacements and the footer, including edited wording and a second pass. Isolated checks covered the clock parser, time labels and number labels. These checks used temporary local test code. They did not run against a database.
- The product diff passed the whitespace check. No test screenshots or PNGs were created.

Run the repeatable local tests from the repository root in Bash or Zsh.

```sh
node --test $(find pb_{me_portal,me_portal_website,mission,new_hire,timeoff,ess_workforce,payruns,me_portal_comm,ask_hr}/tests -name '*.test.*')
python3 -B -m unittest discover -s pb_ess_workforce/tests -p 'test_screen_terms.py'
python3 -B -m unittest discover -s pb_mission/tests -p 'test_screen_terms.py'
```

### Practice checks still required

1. Use an isolated, neutralised practice copy with all nine modules already installed at their previous versions. Keep email, external connections and scheduled jobs off. Activate Vietnamese and Indonesian and enable both on the website before upgrading. Keep examples of old default text and separately edited customer wording, including a footer link.
2. Use the normal clone-only test runner, pinned to that practice database and private files. Add these arguments to upgrade and run the module tests.

```sh
-u pb_ask_hr,pb_ess_workforce,pb_me_portal,pb_me_portal_comm,pb_me_portal_website,pb_mission,pb_new_hire,pb_payruns,pb_timeoff \
  --test-enable \
  --test-tags /pb_ask_hr,/pb_ess_workforce,/pb_me_portal,/pb_me_portal_comm,/pb_me_portal_website,/pb_mission,/pb_new_hire,/pb_payruns,/pb_timeoff \
  --stop-after-init
```

3. Check the installed versions below, the changed defaults and the untouched customer edits. Verify both old PDF descriptions and the footer. Rebuild the website and back-office assets and check for stylesheet or template errors. Use a fresh browser session with the new offline worker.
4. In the dedicated test Chrome session, run the table above with the same demo records. Use a signed-out visitor, employee, leave approver, HR administrator and payroll officer as appropriate. With Playwright, check the results after each action, including save and reopen, empty lists, loading, errors and recovery.
5. Measure at 1440, 1280, 768 and 390 px. Check text size, alignment, overflow, the last item in each panel and keyboard focus. Check normal, hover, selected and disabled states where applicable. Require at least 4.5:1 contrast for normal text and 3:1 for large text.
6. Inspect the rendered screens in Chrome at each width. Compare employee pages with the established payslip screen and back-office panels with the Time Off main card. Record functional results, measurements and visual findings separately. Retest any failures and remove only screenshots made by this run. Close the dedicated test session and finish the disposable copy when done.

The practice database, real upgrade, stylesheet build and rendered Chrome checks were unavailable in this sandbox. There are no measured screen or contrast results yet.

## Files and versions

Paths below are relative to each module's folder. Each manifest moves up one patch step.

### `pb_ask_hr` · `19.0.1.3.2` → `19.0.1.3.3`

- `__manifest__.py`
- `i18n/id_ID.po`
- `i18n/vi_VN.po`
- `migrations/19.0.1.3.3/post-migrate.py`
- `tests/test_po_gate.py`
- `views/portal_templates.xml`

### `pb_ess_workforce` · `19.0.1.9.4` → `19.0.1.9.5`

- `__manifest__.py`
- `controllers/portal.py`
- `i18n/id_ID.po`
- `i18n/vi_VN.po`
- `migrations/19.0.1.9.5/post-migrate.py`
- `models/ess_workforce.py`
- `static/src/interactions/leave_form.js`
- `static/src/scss/ess_workforce.scss`
- `tests/js/leave_numbers.test.mjs`
- `tests/test_p8_portal.py`
- `tests/test_s4_fix1_portal.py`
- `tests/test_screen_terms.py`
- `tests/test_wf2p6c_ask_again.py`
- `views/portal_templates.xml`

### `pb_me_portal` · `19.0.3.12.5` → `19.0.3.12.6`

- `__manifest__.py`
- `i18n/id_ID.po`
- `i18n/vi_VN.po`
- `migrations/19.0.3.12.6/post-migrate.py`
- `models/pb_me_home.py`
- `static/src/scss/me_portal.scss`
- `tests/test_me_home.py`
- `tests/test_me_home_cards.py`
- `views/portal_templates.xml`

### `pb_me_portal_comm` · `19.0.1.2.3` → `19.0.1.2.4`

- `__manifest__.py`
- `i18n/id_ID.po`
- `migrations/19.0.1.2.4/post-migrate.py`
- `tests/test_po_gate.py`

### `pb_me_portal_website` · `19.0.1.5.3` → `19.0.1.5.4`

- `__init__.py`
- `__manifest__.py`
- `i18n/id_ID.po`
- `i18n/vi_VN.po`
- `migrations/19.0.1.5.4/post-migrate.py`
- `models/website.py`
- `static/src/scss/pbme_appbar.scss`
- `static/src/scss/phone_app.scss`
- `static/src/worker/offline_clock.js`
- `tests/appbar.test.cjs`
- `tests/offline_clock.test.cjs`
- `tests/test_phone_app.py`
- `views/pbme_chrome.xml`
- `views/phone_app.xml`

### `pb_mission` · `19.0.1.14.8` → `19.0.1.14.9`

- `__manifest__.py`
- `static/src/js/pb_dock.js`
- `tests/approval_dock.test.mjs`

### `pb_new_hire` · `19.0.1.10.10` → `19.0.1.10.11`

- `__manifest__.py`
- `i18n/id_ID.po`
- `i18n/pb_new_hire.pot`
- `i18n/vi_VN.po`
- `models/studio.py`
- `models/studio_welcome.py`
- `static/src/js/step_role.js`
- `tests/test_welcome.py`

### `pb_payruns` · `19.0.3.6.6` → `19.0.3.6.7`

- `__manifest__.py`
- `i18n/vi_VN.po`
- `migrations/19.0.3.6.7/post-migrate.py`
- `models/pb_payruns.py`
- `static/src/js/payrun_screen.js`
- `static/src/js/payruns.js`
- `static/src/js/payruns_kanban.js`
- `static/src/scss/payruns.scss`
- `tests/js/board.test.mjs`
- `tests/test_run_screen.py`

### `pb_timeoff` · `19.0.1.27.1` → `19.0.1.27.2`

- `__manifest__.py`
- `i18n/id_ID.po`
- `i18n/vi_VN.po`
- `learn_manifest.py`
- `models/hr_leave_approval.py`
- `models/leave_calendar_mine.py`
- `models/timeoff_request.py`
- `static/src/js/pb_timeoff.js`
- `static/src/scss/portal_holidays.scss`
- `static/src/xml/pb_timeoff.xml`
- `static/src/xml/timeoff_tabs.xml`
- `tests/approval_queue.test.mjs`
- `tests/test_leave_approval.py`
- `tests/test_portal3_leave_calendar.py`
- `views/portal_holidays.xml`
- `views/portal_leave_calendar.xml`

## Round 2

29 December 2026 · All eight review findings are addressed in the working files. The notes below replace the earlier guidance on P8, P12 and S3. The practice upgrade and Chrome checks still need an operator. No commit, push or deployment was made.

### Changes and screen checks

| Finding | Result | Check on the practice copy |
| --- | --- | --- |
| 1 · Leave calendar | **Fixed.** The calendar handles an unset language. The server sends both sizes of weekday label. The phone view no longer checks the language itself. | Open the calendar with no language set, then in English, Vietnamese and Indonesian. Check seven headings on both layouts. Vietnamese must show **T2 T3 T4 T5 T6 T7 CN**. |
| 2 · My Leave | **Fixed.** The shared number format now covers expired days, next-year reservations, used and remaining days, pending requests, earned days, the next credit and days available before they are earned. The next-year card also uses it. The underlying day amounts stay numeric. | In Vietnamese, give the test employee an expired allowance and 10.5 current days. Check **Còn 10,5 ngày** and **Đã dùng 0/10,5 ngày**. Check a monthly credit, a half-day pending request and a next-year reservation. Repeat in Indonesian. Whole numbers have no trailing zero. English uses a decimal point. |
| 3 · Home greeting | **Fixed.** When both ends of the public name could be family names, Home keeps the full name. Otherwise the earlier short-name rule applies. | Expect **Nguyễn Thị Mai** and **Mai Nguyễn** in full, **An** for Nguyễn Văn An and **Lan** for Lan Nguyen. Unlisted or compound names can still be ambiguous. |
| 4 · Add employee | **Fixed.** A task has its own form link in every sign-in mode. The review distinguishes that link from the separate welcome invitation. This changes the description only. | Compare email sign-in, employee number with and without email, and no sign-in. Each form must mention its own link, including when the welcome message says no invitation will be sent. |
| 5 · P8 missing-day link | **Clarified and tested.** This is an **explicit week** in the link. Home still counts its own week. There is no change in which week it searches. The test now puts both sample dates inside the week requested. | Check the link from Home and the reminder against the week shown. For example, 1 January 2027 belongs to the week beginning 28 December 2026. Expect `?week=2026-12-28`. The phone timesheet uses short dates. The wider overtime table still shows the swipe hint. |
| 6 · Learn | **Fixed.** The lesson, walkthrough, screen guidance, practice button, Time Off help and actual button use **Apply for leave** and **Đăng ký nghỉ thay**. | Compare the Time Off header with lesson L21, the guided walkthrough and the practice screen in both languages. Check the button still opens the form for another employee. |
| 7 · Consistent wording | **Fixed.** Six more Vietnamese pay scheme messages use **chế độ lương**. Thirteen Indonesian portal messages now use **atasan** or **HR**. | In Vietnamese check the first pay run, default figures, recalculation and the split confirmation. In Indonesian check Home, Goals, My Requests, overtime reminders and profile changes waiting for or approved by HR. |
| 8 · Expenses | **Fixed.** The submitted state, employee claim, My Requests and back-office search filter now say **Waiting for approval**. | Submit an expense. Check the list, detail, My Requests and filter. Expect **Đang chờ duyệt** and **Menunggu persetujuan** in the other languages. Confirm filtering still finds the submitted claim. |

### Lesson source and stored translations

The lesson source is `docs/tutorial_poc/author/data.js`. Run `python3 -B docs/tutorial_poc/author/tools/gen_learn_data.py` after editing it. The generator rewrote only `pb_learn/static/content/learn_content.json`. The practice button in `pb_learn/static/src/engine/screens.js`, the product anchor description in `pb_learn/static/src/anchors.json` and Time Off's own field help in `pb_timeoff/learn_manifest.py` are maintained separately.

The existing `pb_me_portal/migrations/19.0.3.12.6/post-migrate.py` now includes seven more Indonesian view entries. The portal script covers 12 entries in total. The five translation scripts together cover 55 entries, plus the separate website footer check. Each change requires a match with the old wording. All six additional pay scheme terms and the other six Indonesian portal terms come from code. Expense translations keep their existing local wording under the corrected English source. No second migration or version was added to the Round 1 modules.

**Use a practice copy from before Round 1 for the upgrade test.** A database already at `pb_me_portal` version `19.0.3.12.6` will skip the extended migration on a same-version upgrade. Check an old default and a customer-edited translation side by side.

### Round 2 files and versions

Paths are relative to each module. The three newly included modules each have one patch increase. The five modules already changed in Round 1 keep their pending versions.

| Module | Version | Files changed in this round |
| --- | --- | --- |
| `pb_leave_setup` | `19.0.1.10.0` → `19.0.1.10.1` | `__manifest__.py`, `models/ess_workforce.py`, `views/portal_templates.xml`, `tests/test_balances.py` |
| `pb_learn` | `19.0.20.13.63` → `19.0.20.13.64` | `__manifest__.py`, `static/content/learn_content.json`, `static/src/anchors.json`, `static/src/engine/screens.js`, `tests/test_bundle.py`, plus the lesson source named above |
| `pb_me_expense` | `19.0.1.2.3` → `19.0.1.2.4` | `__manifest__.py`, `models/expense_claim.py`, `models/me_expense.py`, `models/pb_me_home.py`, `views/expense_claim_views.xml`, `views/portal_templates.xml`, `i18n/vi_VN.po`, `i18n/id_ID.po`, `tests/test_expense.py`, `tests/test_pages.py`, `tests/test_po_gate.py` |
| `pb_ess_workforce` | `19.0.1.9.5` | `models/ess_workforce.py` |
| `pb_me_portal` | `19.0.3.12.6` | `models/pb_me_home.py`, `i18n/id_ID.po`, `migrations/19.0.3.12.6/post-migrate.py`, `tests/test_me_home.py`, `tests/test_phone_polish_source.py` |
| `pb_new_hire` | `19.0.1.10.11` | `models/studio_welcome.py`, `i18n/pb_new_hire.pot`, `i18n/vi_VN.po`, `i18n/id_ID.po`, `tests/test_welcome.py` |
| `pb_payruns` | `19.0.3.6.7` | `i18n/vi_VN.po`, `tests/test_run_screen.py` |
| `pb_timeoff` | `19.0.1.27.2` | `models/leave_calendar_mine.py`, `views/portal_leave_calendar.xml`, `tests/test_portal3_leave_calendar.py`, `i18n/vi_VN.po`, `learn_manifest.py` |

### Round 2 test results

- **73 JavaScript tests and 9 Python wording tests passed** for the combined work. These counts include the Round 1 tests.
- All six generated lesson files matched the source. The generator reported three existing long sentences in unrelated lessons and a payslip walkthrough.
- Local checks passed for syntax, translation files, replacement fields, markup and whitespace. Simulated upgrades checked all 55 entries and the footer for exact matches, preserved edits and a second pass.
- Separate local simulations checked calendar labels with no language, greeting names, Home's week, form links, expense wording, leave amounts after expiry and reservations, the lesson and the phone table layout rules. These used sample values and stand-in records. The full application tests still need the practice copy.

Rerun these local checks from the repository root using Bash or Zsh.

```sh
node --test $(find pb_{me_portal,me_portal_website,mission,new_hire,timeoff,ess_workforce,payruns,me_portal_comm,ask_hr,learn,leave_setup,me_expense}/tests -name '*.test.*')
python3 -B -m unittest discover -s pb_ess_workforce/tests -p 'test_screen_terms.py'
python3 -B -m unittest discover -s pb_mission/tests -p 'test_screen_terms.py'
python3 -B docs/tutorial_poc/author/tools/gen_learn_data.py --check
```

For both rounds together, use the isolated practice procedure above with **all 12 modules** installed and both languages enabled. Replace the earlier nine-module test arguments with these.

```sh
-u pb_ask_hr,pb_ess_workforce,pb_learn,pb_leave_setup,pb_me_expense,pb_me_portal,pb_me_portal_comm,pb_me_portal_website,pb_mission,pb_new_hire,pb_payruns,pb_timeoff \
  --test-enable \
  --test-tags /pb_ask_hr,/pb_ess_workforce,/pb_learn,/pb_leave_setup,/pb_me_expense,/pb_me_portal,/pb_me_portal_comm,/pb_me_portal_website,/pb_mission,/pb_new_hire,/pb_payruns,/pb_timeoff \
  --stop-after-init
```

The practice database, real upgrade and rendered Chrome checks remain unverified. Use the widths and roles above and include an expense reviewer for the search filter. No test screenshots or PNGs were created.

## Round 3

29 December 2026 · All 19 items are addressed locally. **Đợt lương** now means a pay run. **Kỳ lương** means a pay period. This replaces the earlier wording decision.

### Changes and offline checks

Files below are relative to the named module unless a full repository path is shown. The cross-module checks are in `tools/tests/test_employee_screen_review.py`.

| Item | Change and files | Offline result |
| --- | --- | --- |
| R3-1 | `pb_ess_workforce/i18n/id_ID.po` uses **Lembur akhir pekan** for both weekend rules. Extended `tests/test_p8_portal.py` and `tests/test_screen_terms.py`. | Both Indonesian names passed. |
| R3-2 | Updated `pb_lifecycle/tests/data/wf2p5b_english_baseline.json` and `tools/workflow_studio/chrome_test_p3a.cjs` and `chrome_test_p6c.cjs`. | Verified exactly seven replacements across five sections and four script replacements. The custom test stage is unchanged. |
| R3-3 | `pb_me_trip` now uses **Waiting for approval** in `models/me_trip.py`, both language files and `tests/test_me_trip.py`. | Trip and expense labels matched in all three languages. |
| R3-4 | `pb_me_portal_website/views/pbme_chrome.xml` overrides sign-in words only for Vietnamese and Indonesian. | Checked the inherited form and fallback expressions for English, French, Thai and no language, plus both overrides. |
| R3-5 | `pb_me_portal/models/pb_me_home.py` keeps ambiguous names and suffixes intact. Extended `tests/test_me_home.py`. | Checked the reported names, both name orders and an empty name. The rule still infers name order from public text. |
| R3-6 | `pb_new_hire/models/studio_welcome.py` names the three supported letter languages in the reader's language and falls back to the language record. Updated the translation template, both language files and `tests/test_welcome.py`. | Checked Vietnamese and Indonesian readers and the French fallback. |
| R3-7 | `pb_payruns/models/pb_payruns.py` reads the decimal mark for short amounts from the active language. | Checked six language settings and an unset language. |
| R3-8 | `pb_me_portal_website/models/website.py` guards the one-time footer repair called by `migrations/19.0.1.5.4/post-migrate.py` and the installation hook. | A repeat pass made no further change. Inactive languages, empty views and customer edits were preserved. Enabling Vietnamese later still needs a separate rerun of the repair. |
| R3-9 | `pb_me_portal_website/tests/test_phone_app.py` checks English and French too. Each uninstalled language is skipped with a reason. | Checked the base French strings and override logic. HTTP test pending. |
| R3-10 | Rebuilt `pb_payruns/migrations/19.0.3.6.7/post-migrate.py` for ten stored terms, including both action names and the shared payroll model and field. | Checked local history and simulated known defaults, edited text and a second pass. Actual stored values remain unverified. |
| R3-11 | `pb_payruns/i18n/vi_VN.po` distinguishes runs from periods. Updated `tests/test_run_screen.py`. | Only the four period labels use **kỳ lương**. |
| R3-12 | `pb_new_hire/i18n/vi_VN.po` uses **chế độ lương** on both remaining scheme controls. | Both labels passed. |
| R3-13 | The same file uses **đường dẫn** for form and welcome links. | Both form messages retain **riêng** to distinguish the links. |
| R3-14 | `pb_ess_workforce/i18n/id_ID.po` uses **HR** for account help and **jam masuk dan jam keluar** in the 16-hour error. | Both wording checks passed. |
| R3-15 | `pb_timeoff/static/src/js/timeoff_fix.js` refreshes **Needs you** after a blocked request is refused. | `tests/approval_queue.test.mjs` verified success, missing reason and failed refusal. |
| R3-16 | `pb_ess_workforce/models/ess_workforce.py`, `views/portal_templates.xml` and `static/src/interactions/leave_form.js` share the page's decimal mark. Updated `pb_timeoff/models/timeoff_request.py` too. | Server samples and `tests/js/leave_numbers.test.mjs` passed, including a custom mark, French, German, missing language and `sr@latin`. |
| R3-17 | `pb_payruns/models/pb_payruns.py` and `static/src/js/payrun_screen.js` use the reader's separators for full and bare figures. | Checked negative amounts, two-decimal currency, whole dong and differing group marks. |
| R3-18 | `pb_payruns/tests/js/board.test.mjs` now exercises the board, kanban cards and open run with named substitutions. | All 35 checks passed, including 2 and 20 billion. |
| R3-19 | `pb_ess_workforce/controllers/portal.py` preselects a correction date only for a populated week. Extended `tests/test_p8_portal.py`. | Both an empty week and a populated week passed. |

### Versions and handover

`pb_me_trip/__manifest__.py` moves from `19.0.1.1.2` to `19.0.1.1.3`. The six other product modules keep their pending patch versions from the previous rounds. Only test data changed in `pb_lifecycle`.

**74 JavaScript tests and 19 offline Python tests passed.** Syntax, translation compilation, stored-term coverage and whitespace checks passed. Rerun from the repository root in Bash or Zsh.

```sh
TMPDIR="$PWD" node --test $(find pb_{me_portal,me_portal_website,mission,new_hire,timeoff,ess_workforce,payruns,me_portal_comm,ask_hr,learn,leave_setup,me_expense,me_trip}/tests -name '*.test.*')
python3 -B tools/tests/test_employee_screen_review.py
python3 -B -m unittest discover -s pb_ess_workforce/tests -p 'test_screen_terms.py'
python3 -B -m unittest discover -s pb_mission/tests -p 'test_screen_terms.py'
```

**For the operator** — use a practice copy from before Round 1. Add `pb_me_trip` to the Round 2 upgrade and test lists and include `/pb_lifecycle` in the test tags. Enable Vietnamese, Indonesian and French before the upgrade. Check both pay-run action names, the shared model and field, and the five updated view terms against their actual stored values. Run the expense baseline test on its matching fixture and both workflow Chrome scripts. Check the sign-in form, blocked refusal, leave preview, empty timesheet and full and compact pay figures in Chrome before recording.

No database, service, browser or recording was used in this round. No screenshots were created. No commit, push or deployment was made.

## Round 4

**All 12 items were fixed in the worktree.** The 74 JavaScript tests and 23 offline Python tests passed. The pay-run board test includes 74 individual checks. The Python checks include `tools/tests/test_employee_screen_review.py`. No database, service, browser or recording was used. No screenshots were created. No commit, push or deployment was made.

| Item | Files and change | Checked offline | Still needs a running test copy |
|---|---|---|---|
| R4-1 | `pb_payruns/static/src/js/payrun_screen.js` shows ungrouped figures when the language has no thousands mark. | `pb_payruns/tests/js/board.test.mjs` passed with both `false` and an empty string, including negative amounts. | Open a pay run with grouping turned off. |
| R4-2 | The same screen keeps the whole amount in bold. | The board test covered nine combinations, including ordinary and nonbreaking spaces, an apostrophe and a custom mark. It checked punctuation separately. | Inspect the rendered sentence. |
| R4-3 | `pb_payruns/models/pb_payruns.py` formats the balance gap with the reader’s group mark. Extended `tests/test_run_screen.py`. | Compared whole gaps and full amounts across languages, including Vietnamese, Indonesian and an empty mark. | Check both balance warnings on a run with a gap. |
| R4-4 | `pb_me_portal/models/pb_me_home.py` recognises equivalent Unicode spellings and looks beyond the surname list. Extended `tests/test_me_home.py`. | Checked all four reported names, a decomposed spelling, unlisted surnames, Dutch and French names, job titles and suffixes. | Check the Home greeting. Name order is inferred from the public name and can still be ambiguous. |
| R4-5 | `pb_me_portal_website/tests/test_phone_app.py` clears cookies before each sign-in check and reads French wording from the installed base form. | Simulated four site defaults and four page languages, including alternate French wording. | Check actual redirects and translated forms. |
| R4-6 | `pb_payruns/learn_manifest.py` matches the three screen headings. Removed the obsolete confirmation from `i18n/vi_VN.po` and `migrations/19.0.3.6.7/post-migrate.py`. | Compared the Guide with the screens and the starting revision. All three new mismatches are gone. | Compare the three Guide cards with the open run. |
| R4-7 | `pb_payruns/i18n/vi_VN.po` uses **đợt lương** in both rejection messages. | Verified both exact translations. | Reject a test run and check both messages. |
| R4-8 | `pb_me_trip/i18n/id_ID.po` and `pb_me_portal_comm/i18n/id_ID.po` use **Di HR** and **Perlu akses HR.** | Verified both entries. | Check the trip status and access message. |
| R4-9 | `tools/workflow_studio/data_p5b_scope.json` expects **Waiting for approval** in both expense rows. | Matched the code and stored selection rows to the Indonesian translation. | Run the workflow language check against installed terms. |
| R4-10 | In `pb_expenses_hub`, updated `models/pb_expense_claims.py`, `static/src/xml/expenses_hub.xml`, the comment in `static/src/js/claims_lens.js`, `i18n/vi_VN.po`, `tests/test_expenses_hub.py` and `__manifest__.py`. | Verified the status, first filter, submitted claims and both empty messages. Vietnamese stays **Chờ duyệt**. | Check populated and empty Claims screens. |
| R4-11 | In `pb_payrun_wizard`, updated `i18n/vi_VN.po`, `__manifest__.py` and `migrations/19.0.1.49.4/post-migrate.py`. Only five pay-period messages still use **kỳ lương**. | Checked placeholders, sentence starts and 25 revisions of the translation file. Only the extra-run people label and help need stored changes. Each had one shipped default. | Upgrade and inspect the wizard, including a custom label and help. |
| R4-12 | `pb_payruns/migrations/19.0.3.6.7/post-migrate.py` changes the single payslip field to **Đợt lương**. The shared model stays **Các đợt lương**. | Simulated the old defaults, including the shared plural, and verified the two targets separately. | Verify the field and model after upgrade. |

Both migrations preserved custom and blank text in simulations. A second pass made no further edits. Missing records, changed English sources, inactive languages and different record types were skipped. The checks covered nine pay-run entries and two wizard entries.

Syntax, whitespace, translation compilation and the Learn generator check passed. Three translation files still have missing header details. The generator flagged three long sentences. The full Guide comparison found exactly the same 10 older mismatches as `e01565cef`.

**Known limit accepted for this round.** About 15 other modules supply competing Vietnamese names for the shared pay-run model. They were left unchanged. The `pb_payruns` migration repairs known defaults on existing installations. A fresh installation can still show the shared plural on the single-run field.

### All module version changes since `e01565cef`

Round 4 adds `pb_expenses_hub` and `pb_payrun_wizard`. The other 13 modules keep the pending versions from earlier rounds.

| Module | Starting version | Worktree version |
|---|---|---|
| `pb_ask_hr` | `19.0.1.3.2` | `19.0.1.3.3` |
| `pb_ess_workforce` | `19.0.1.9.4` | `19.0.1.9.5` |
| `pb_expenses_hub` | `19.0.1.2.0` | `19.0.1.2.1` |
| `pb_learn` | `19.0.20.13.63` | `19.0.20.13.64` |
| `pb_leave_setup` | `19.0.1.10.0` | `19.0.1.10.1` |
| `pb_me_expense` | `19.0.1.2.3` | `19.0.1.2.4` |
| `pb_me_portal` | `19.0.3.12.5` | `19.0.3.12.6` |
| `pb_me_portal_comm` | `19.0.1.2.3` | `19.0.1.2.4` |
| `pb_me_portal_website` | `19.0.1.5.3` | `19.0.1.5.4` |
| `pb_me_trip` | `19.0.1.1.2` | `19.0.1.1.3` |
| `pb_mission` | `19.0.1.14.8` | `19.0.1.14.9` |
| `pb_new_hire` | `19.0.1.10.10` | `19.0.1.10.11` |
| `pb_payrun_wizard` | `19.0.1.49.3` | `19.0.1.49.4` |
| `pb_payruns` | `19.0.3.6.6` | `19.0.3.6.7` |
| `pb_timeoff` | `19.0.1.27.1` | `19.0.1.27.2` |

## Round 5

**Fixed all 25 findings in the worktree.** All 75 JavaScript tests and 32 offline Python tests passed. The approval tests used the actual panel and queue code with simulated replies. The layout checks covered source rules only. The table lists the browser and upgrade checks still open.

No database, service, browser or recording was used. No screenshots were created. The video tooling was left untouched. No commit, push or deployment was made.

### Findings and checks

The shared Python checks are in `tools/tests/test_employee_screen_review.py`. File names below are relative to the module named in each row. The remaining checks use the reported employee widths of 390 and 1280 pixels and the office width of 1280 pixels.

| Item | Files and change | Passed offline | Still to check on a practice copy |
|---|---|---|---|
| R5-1 | `pb_ess_workforce/views/portal_templates.xml` uses the same eligible days for the form and its list. Added the empty message in `i18n/vi_VN.po` and `i18n/id_ID.po`. | Future, already requested and partly open weeks. | Check the empty week has no send button and an open day can be sent. |
| R5-2 | `pb_me_expense/models/me_expense.py` and `pb_me_trip/models/me_trip.py` show **Your manager** on employee pages. Updated both languages in each module. | Checked both helpers and a renamed step. The saved route is unchanged. | Check the trip preview, claim and trip details, and sent messages. |
| R5-3 | `pb_me_expense/models/me_expense.py`, `pb_me_expense/models/pb_me_home.py` and `pb_me_portal/models/pb_me_home.py` put draft claims under **Waiting on you** and incomplete fixes under **With someone**. | Checked both mappings and the unchanged rule for finished items. | Take back a claim and save a fix without times. Compare the counts and **Done**. |
| R5-4 | `pb_ess_workforce/models/ess_workforce.py` and `pb_me_portal/models/pb_me_home.py` use **Waiting for approval** for submitted fixes. | Compared the timesheet result and request status. | Send a fix with times and compare both pages. |
| R5-5 | `pb_me_portal/static/src/scss/me_portal.scss` extends the fixed tax column over the 12 px inset. | Checked offset and padding. | Swipe the English table at 390 px. Check the extra padding at rest and the left edge while scrolling. |
| R5-6 | `pb_me_expense/models/me_expense.py` and `i18n/vi_VN.po` translate the current step and progress steps. | Checked **Quản lý của bạn** and **Người duyệt tài chính**. | Compare the Vietnamese banner, sent message and steps. |
| R5-7 | `pb_ess_workforce/views/portal_templates.xml` formats all six timesheet figures with the page’s decimal mark. | Checked zero, negative hours, fractions and the numeric warning rule. | Compare Vietnamese totals and rows, including a zero-minute day. |
| R5-8 | `pb_ess_workforce/models/ess_workforce.py` formats shift cards and week totals with the same helper. | Checked 7.75 hours as **7,75** and an empty week as **0**. | Compare Vietnamese shift cards, totals and Home. |
| R5-9 | `pb_ess_workforce/views/portal_templates.xml` formats the approved total and three overtime columns. | Checked all four expressions with different decimal marks. | Compare Vietnamese whole and fractional hours. |
| R5-10 | `pb_ess_workforce/models/ess_workforce.py`, `views/portal_templates.xml` and `static/src/scss/ess_workforce.scss` give overtime a short phone date and a wider type column. | Checked the phone date element, no-wrap date and type width. | Check Vietnamese dates on one line, types on one or two lines and sideways scrolling. |
| R5-11 | `pb_ess_workforce/models/ess_workforce.py` labels weeks by date. `views/portal_templates.xml` hides the count for an empty week. | Checked this week, next week, later weeks and a distant empty week. | Navigate across a year boundary and inspect the headings and badges. |
| R5-12 | `pb_me_portal_website/controllers/login.py`, `controllers/__init__.py` and both language files replace only the standard failed sign-in message in Indonesian and Vietnamese. | Checked both languages, unchanged English and French, other errors and empty responses. | Check a failed sign-in, then a successful sign-in. |
| R5-13 | `pb_ess_workforce/models/ess_workforce.py` and `views/portal_templates.xml` share the hours formatter across all three pages. | Checked comma, point and custom marks, whole hours, quarters and negative zero. | Compare all three Indonesian pages. |
| R5-14 | `pb_pay/models/pb_pay_bands.py` uses the language formatter for salary, bands and changes. | Verified the formatter receives the current environment and currency precision. Tested symbol placement with simulated output. | Reveal pay and compare Indonesian grouping with the payslip. |
| R5-15 | `pb_pay/i18n/id_ID.po` uses **atasan** and **HR** in the pay note and related messages. Added `migrations/19.0.3.10.8/post-migrate.py`. | Matched the stored note to the view, template and previous default. Tested the update twice. | Check the note and the messages for hidden pay and missing contracts. |
| R5-16 | `pb_me_trip/static/src/scss/me_trip.scss` puts the phone badge below the trip details. | Checked grid placement and word wrapping. | Check the full place, reference and badge on a phone. |
| R5-17 | `pb_me_trip/i18n/id_ID.po` and `migrations/19.0.1.1.4/post-migrate.py` correct both trip duration phrases. | Matched both translation keys to the form and tested the guards. | Pick one day and three days after upgrade. |
| R5-18 | `pb_me_expense/models/me_expense.py` and `i18n/id_ID.po` use **Atasan langsung** and **Pemberi persetujuan keuangan**. | Checked both default titles and a custom title. | Compare the Indonesian banner, sent message and steps. |
| R5-19 | The overtime files in R5-10 also cover Indonesian. | Checked the shared one-line date and 11 em type width. | Check a weekend request at 390 px. |
| R5-20 | `pb_me_portal_website/static/src/scss/pbme_appbar.scss` gives the phone title more space. | `tests/appbar.test.cjs` checked font size, wrapping, language width and control spacing. | Check **Pemberitahuan** fits on one line with all controls visible. |
| R5-21 | `pb_ess_workforce/static/src/scss/ess_workforce.scss` stacks the leave fields when two 150 px columns cannot fit. | Checked the grid rule. | Verify the date edges and **Sehari penuh** at 1280 px and the two dates at 390 px. |
| R5-22 | The top bar files in R5-20 also cover long titles. | Checked the line height and wrapping rules without truncation. | Check the Indonesian Ask HR, work error and trip detail titles fit within two lines. |
| R5-23 | The tax rule in `pb_me_portal/static/src/scss/me_portal.scss` also covers Indonesian. | Checked the 12 px inset is covered. | Swipe to the last column and inspect the left of **Periode**. |
| R5-24 | `pb_mission/static/src/js/pb_dock.js` announces decisions. `pb_timeoff/static/src/js/pb_timeoff.js` refreshes rows, tabs and totals for panel decisions. | `pb_timeoff/tests/approval_queue.test.mjs` checked refusal, full and partial batches, failed decisions and no duplicate list refresh. | Refuse from **Needs you** and verify the English queue and counts immediately. |
| R5-25 | The same two scripts and queue test cover approval in Vietnamese. | Checked approval, removal of the row, selection count, tabs and totals. | Approve from **Chờ bạn xử lý** and confirm the old item cannot be approved again. |

Also extended the application tests in `pb_ess_workforce/tests/test_p8_portal.py`, `pb_me_expense/tests/test_expense.py` and `test_po_gate.py`, `pb_me_portal/tests/test_my_requests.py`, `pb_me_portal_website/tests/test_phone_app.py`, `pb_me_trip/tests/test_me_trip.py` and `pb_pay/tests/test_pay_review.py`. Those tests require a running practice copy and were not run here.

The two upgrade scripts cover exactly three stored Indonesian messages. Each had one old default in local history. Simulations preserved edited wording, skipped inactive Indonesian and made no second change. The new timesheet message has no old default to replace.

Python, JavaScript, XML expressions, whitespace and all nine translation files passed their checks. Three files still have incomplete translation headers. The stylesheet checks covered the source rules and matching braces. No stylesheet compiler was available locally.

### All module version changes since `e01565cef`

Round 5 advances the eight modules changed this round so a copy already on Round 4 can pick up the changes. The table includes the earlier rounds.

| Module | Starting version | Worktree version |
|---|---|---|
| `pb_ask_hr` | `19.0.1.3.2` | `19.0.1.3.3` |
| `pb_ess_workforce` | `19.0.1.9.4` | `19.0.1.9.6` |
| `pb_expenses_hub` | `19.0.1.2.0` | `19.0.1.2.1` |
| `pb_learn` | `19.0.20.13.63` | `19.0.20.13.64` |
| `pb_leave_setup` | `19.0.1.10.0` | `19.0.1.10.1` |
| `pb_me_expense` | `19.0.1.2.3` | `19.0.1.2.5` |
| `pb_me_portal` | `19.0.3.12.5` | `19.0.3.12.7` |
| `pb_me_portal_comm` | `19.0.1.2.3` | `19.0.1.2.4` |
| `pb_me_portal_website` | `19.0.1.5.3` | `19.0.1.5.5` |
| `pb_me_trip` | `19.0.1.1.2` | `19.0.1.1.4` |
| `pb_mission` | `19.0.1.14.8` | `19.0.1.14.10` |
| `pb_new_hire` | `19.0.1.10.10` | `19.0.1.10.11` |
| `pb_pay` | `19.0.3.10.7` | `19.0.3.10.8` |
| `pb_payrun_wizard` | `19.0.1.49.3` | `19.0.1.49.4` |
| `pb_payruns` | `19.0.3.6.6` | `19.0.3.6.7` |
| `pb_timeoff` | `19.0.1.27.1` | `19.0.1.27.3` |

## Round 6

**Updated five tests and left five unchanged.** Four tests expected old wording (a). One new test failed in its own setup (b). I found no product regression in these ten failures. The five cases outside the changes (c) include two where the log does not show the exact cause.

### Findings from the 29 December 2026 run

I compared the failures in `P6_R5_TEST_FAILURES.txt` with `git diff e01565cef`. The test names below identify each failure separately.

| Test | Verdict | Evidence and action |
|---|---|---|
| `TestP8Portal.test_empty_timesheet_stays_empty_even_with_a_fix_link` | **b** · Test setup fixed | This test was added after the baseline. Before the controller ran, the mock library inspected a request that only exists during a web visit. I supplied the mock directly. The test still checks that an empty week stays empty and a populated week keeps the selected day. |
| `TestS4Fix1Portal.test_night_shift_fix_goes_through_with_the_out_on_the_next_day` | **a** · Updated | `pb_ess_workforce/models/ess_workforce.py` displays “Waiting for approval” for `submitted`. The test now expects “Đang chờ duyệt” and “Menunggu persetujuan” from the two translation files. It still checks the saved state, eight hours and next-day clock times. |
| `TestWdgapQf3.test_09_cancel_an_approved_leave` | **c** · Unchanged, likely date-related | Cancellation and the restored balance passed for both users. The trace stops during creation of a separate past leave. Three days earlier was Saturday 26 December. Automatic approval can reject a day with no working hours. The final exception is missing, so this cause is unconfirmed. The test, `pb_time_pay/models/leave_hold.py`, `pb_timeoff/models/leave_sent_back.py`, `rize_policy.py`, `leave_rules.py` and `hr_holidays/models/hr_leave.py` have no diff. The change in `hr_leave_approval.py` only adds a display title. |
| `TestExpensePages.test_e1_9_flow_for_an_employee_login` | **a** · Updated | Round 5 changed `_employee_step_title` in `pb_me_expense/models/me_expense.py`. The test now checks “Your manager” alongside the approver’s name in the heading and confirmation. It also checks that the saved step is still “Their manager”. |
| `TestExpensePages.test_e1_9b_flow_for_a_full_account` | **a** · Updated | This account failed at the same assertion in the shared `_flow`. It now checks both the displayed title and the saved title too. |
| `TestMeTripModel.test_e2_4_send_route_authorised` | **a** · Updated | Round 5 changed `_engine_word` in `pb_me_trip/models/me_trip.py`. The test now expects “Your manager” on the employee’s route, checks “Their manager” on the saved step and still compares the remaining steps in order. |
| `TestMeTripPages.test_e2_8_flow_for_an_employee_login` | **c** · Unchanged | The failure is on **Add a line**, before the invalid-date check. The unchanged `_form` omits the hidden `display_currency_id` sent by `pb_me_trip/views/portal_templates.xml`. The unchanged `pb_me_trip/controllers/portal.py` treats the missing ID as a currency change and clears the amount. I reproduced this in both versions. |
| `TestMeTripPages.test_e2_8b_flow_for_a_full_account` | **c** · Unchanged | The same form and controller run for a full account. Both versions kept `1200000` with the matching currency ID and cleared it with a missing or different ID. The diff leaves this submission and assertion untouched. |
| `TestMeTripPages.test_e2_8c_home_tile_in_time` | **c** · Unchanged, cause unconfirmed | The test found no group attribute for the exact `/my/trips` link. It did not find a different group. Both versions of `pb_me_portal/models/pb_me_home.py` returned `time`. The trip tile and shared tile templates in the two modules’ `views/portal_templates.xml` files matched the baseline, as did the test selector. The log has no home page HTML to show which part was missing. |
| `TestHolidaysFacade.test_the_next_holiday_is_worked_out_from_the_servers_clock` | **c** · Unchanged, date-related | The test adds a holiday three days ahead, on 1 January 2027, then reads the 2026 company column. Both versions exclude that day from 2026 and include it in 2027. The separate cross-year result is `next_ahead`. Neither `pb_timeoff/tests/test_holidays.py` nor `pb_timeoff/models/pb_holidays.py` changed. |

### Files changed

- `pb_ess_workforce/tests/test_p8_portal.py`
- `pb_ess_workforce/tests/test_s4_fix1_portal.py`
- `pb_me_expense/tests/test_pages.py`
- `pb_me_trip/tests/test_me_trip.py`
- `docs/handovers/helpvideos/P6_REVIEW2_PRODUCT_FIX_REPORT.md` (this section)

### Checks

All 32 offline tests passed, covering 22 employee screen checks, six workforce checks and four mission checks. All four edited test files compiled and passed the whitespace check. With simulated requests and records, I reproduced the original mock error and ran the revised timesheet test against the controller. I checked both translations, both manager title helpers and the expense template. I also compared the trip form, tile and holiday results against `e01565cef` offline.

The full module tests still need a practice rerun. If the leave and home tile cases recur, the final leave exception and the returned home page around the trip link would help confirm their causes. No product files, databases, services or video tools were changed. No commit, push or deployment was made.
