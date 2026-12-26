# MOBILEAPP P5 · Phone polish

Local on P4 2f405c79a. No commit, push, deployment or stash changes. Concurrent website settings edits preserved.

- Amounts: `pb_me_portal/views/portal_templates.xml:336,368,791,832,842` marks all six monetary expressions. `pb_me_portal/static/src/interactions/pay_amounts.js:7` masks values below 768px, supports session-only reveal, resize, storage failure and accessible hidden text. `pb_me_portal/static/src/scss/phone_home.scss:158` provides the 44px button. Desktop and script-free amounts remain visible; PDF paths unchanged.
- Titles: translated plain tab titles in `pb_me_portal/views/portal_templates.xml:763`, `pb_ess_workforce/views/portal_templates.xml:140`, `pb_me_details/views/portal_templates.xml:84`, `pb_me_expense/views/portal_templates.xml:215`, `pb_me_letters/views/portal_templates.xml:30`, `pb_me_portal_comm/views/portal_templates.xml:140`, `pb_me_privacy/views/portal_templates.xml:35`, `pb_me_project_time/views/portal_templates.xml:361`, `pb_me_team/views/portal_templates.xml:100`, `pb_me_trip/views/portal_templates.xml:215`. Both catalogues cover 40 titles and three toggle strings.
- Back: `pb_me_portal_website/static/src/interactions/appbar.js:25` retains More fallback and handles same-site employee history, language prefixes and modified clicks.
- Learn: `pb_learn/static/content/learn_content.json:11054` adds one bilingual intent, including the requirement to reopen with signal within 24 hours. Uses the existing English/Vietnamese content format.
- All 12 module manifests bumped, including versions above cached main for Learn and Team. Updated the pinned portal version test.

Tests: 41 Node passed (six new); two source gates passed (`pb_me_portal/tests/test_phone_polish_source.py:12`). Learn file-only checks: six passed, one unchanged Vietnamese wording failure, plus new lesson check passed (`pb_learn/tests/test_bundle.py:106`). Python/XML/PO, translation extraction for 43 terms, combined SCSS and whitespace passed.

Cannot run full database/HTTP suites, upgrade, Guide Truth registry checks, Playwright measurements or Chrome walkthrough: SSH blocked, PostgreSQL unavailable. Fetch blocked by Git permissions. No test screenshots generated.

## Follow-up

- Removed "(ESS)" from 15 employee tab titles using explicit translated `additional_title` values. All template IDs are preserved. Each of the nine manifests received one patch bump.
  - `pb_ask_hr/views/portal_templates.xml:127,191,278,371`; `pb_ask_hr/i18n/vi_VN.po:212,1840,1845,1850`; `pb_ask_hr/i18n/id_ID.po:12,17,22,27`; `pb_ask_hr/__manifest__.py:27` (19.0.1.3.1).
  - `pb_onboarding/views/portal_templates.xml:79,264,445`; `pb_onboarding/i18n/vi_VN.po:673,678,683`; `pb_onboarding/i18n/id_ID.po:121,126,131`; `pb_onboarding/__manifest__.py:64` (19.0.1.5.1).
  - `pb_hiring/views/portal_templates.xml:102,286`; existing `pb_hiring/i18n/vi_VN.po:33315,33180` and `pb_hiring/i18n/id_ID.po:20438,20303`; `pb_hiring/__manifest__.py:188` (19.0.2.50.1).
  - `pb_assets/views/portal_templates.xml:33`; `pb_assets/i18n/vi_VN.po:680`; `pb_assets/i18n/id_ID.po:131`; `pb_assets/__manifest__.py:50` (19.0.1.4.1).
  - `pb_comp_ben/views/portal_templates.xml:82`; `pb_comp_ben/i18n/vi_VN.po:1998`; `pb_comp_ben/i18n/id_ID.po:12`; `pb_comp_ben/__manifest__.py:52` (19.0.1.8.2).
  - `pb_goals/views/portal_templates.xml:146`; `pb_goals/i18n/vi_VN.po:143`; `pb_goals/i18n/id_ID.po:124`; `pb_goals/__manifest__.py:76` (19.0.1.6.1).
  - `pb_offboarding/views/portal_templates.xml:64`; `pb_offboarding/i18n/vi_VN.po:801`; `pb_offboarding/i18n/id_ID.po:79`; `pb_offboarding/__manifest__.py:63` (19.0.1.6.1).
  - `pb_pip/views/portal_templates.xml:81`; `pb_pip/i18n/vi_VN.po:675`; `pb_pip/i18n/id_ID.po:12`; `pb_pip/__manifest__.py:39` (19.0.1.4.1).
  - `pb_rnr/views/portal_templates.xml:78`; `pb_rnr/i18n/vi_VN.po:191`; `pb_rnr/i18n/id_ID.po:12`; `pb_rnr/__manifest__.py:56` (19.0.1.4.2).
- Your pay, explained (/my/pay): current pay, range endpoints and previous/new pay marked at `pb_pay/views/pb_pay_portal.xml:38,54,58,66,67,68,83,84`. `pb_pay/controllers/portal.py:125,129,157,168` provides the two formatted amounts and the existing translated range sentence for safe insertion of the masks. Percentages stay visible. `pb_pay/__manifest__.py:70` (19.0.3.10.6).
- My Pay Package (/my/compensation): monthly and annual totals, group subtotals, row amounts and awards marked at `pb_comp_ben/views/portal_templates.xml:83,84,100,105,142,164,170,260`. Dates, periods and membership numbers stay visible. Both pages call the existing translated toggle and mask templates and use the existing interaction and styles.
- Checks: seven Node tests passed, three source tests passed via standalone unittest (`pb_me_portal/tests/test_phone_polish_source.py:18,49,62`). XML, Python syntax, all 18 title catalogues, template IDs, ten local patch bumps and whitespace passed. Added a range-sentence rendering regression at `pb_pay/tests/test_pay_review.py:931`. Full application/QWeb tests and Chrome checks remain pending because local application dependencies are absent and server SSH is blocked. No screenshots generated. Local changes only, as requested.

## Final walk fixes

1. `pb_me_portal/views/portal_templates.xml:38` replaces the punch-return address with same-language `/my/home`, without changing the server redirect or removing the result. Node regression in `pb_me_portal/tests/punch_return.test.cjs:9`.
2. `pb_me_portal_website/views/pbme_chrome.xml:23,91` captures the page title before website title inference. `static/src/interactions/appbar.js:13` falls back to the page heading. `static/src/scss/pbme_appbar.scss:21` makes it single-line below 768px.
3. `pb_me_portal_website/views/pbme_chrome.xml:73` labels security and marks its legacy back link. `static/src/scss/pbme_appbar.scss:34` hides that link on phones. Both language catalogues updated at line 289.
4. `pb_ess_workforce/models/hr_attendance.py:48` uses the shared clock formatter. `pb_me_portal_website/static/src/worker/offline_clock.js:99` uses matching two-digit AM/PM times in every language.
5. `pb_me_portal/views/portal_templates.xml:185,193` shows eligible Home tiles in More, including the pay explainer and the package when available. Existing tab exclusions and package eligibility apply. HTTP regressions at `pb_me_portal_website/tests/test_phone_shell.py:132,162`.
6. `pb_learn/static/src/journey/library.js:555` indexes opted-in reference lessons. `static/src/journey/journey.js:302,755` loads and opens them. `static/content/learn_content.json:11059` supplies search aliases, preserving `screens: employees`. Search regression at `tests/js/library.test.mjs:302`.

Checks: 46 phone Node tests passed; Learn Library 122 passed; all Learn JavaScript suites together 820 passed, one existing lesson-panel assertion failed identically on HEAD. Ten file-only Learn tests passed, including both Payslips corpus regressions; existing Vietnamese wording assertion still fails on two unchanged strings. Six standalone phone/offline source assertions passed. Python/XML/PO/SCSS and whitespace passed. Four already-bumped manifests retained.

Could not run database/HTTP suites, upgrade or Chrome walkthrough/measurements: PostgreSQL and SSH unavailable. Full pb_learn application suite remains unverified. No screenshots generated. Fetch blocked by Git permissions. No commit, push, deployment or stash operations.
