# Stage 4 · PayAI beside each question

Tasks 1, 2 and 4 are built locally. See [Send-back 2](#send-back-2) for the latest checks and changes to Fill.

## Decisions

- Drafts never replace a filled answer. After launch, **Use this** fills the reply box only for **Can wait**.
- Existing readers share the reservation and refund rules. The lock is released during calls. Changed results are discarded.
- Settings use separate history. The old limit applies until first save. Otherwise defaults are 200 during set-up and 20 after launch.
- Task 3 and its pay-file tests await the other branch. Both pay options are stored only. No ledger entries, version change, commit, push or deployment.

## Route and fields

- New route `POST /client-setup/payai`. Only allow-list edit at `pb_client_setup/models/access.py:464`.
- No new models. Added fields are listed below.
- `pb.cs.read` — `action`, `question_id`, `outcome`, `charged`, `cache_key`, `explanation`
- `pb.cs.line` — `card_draft`, `card_revision`. Existing evidence can include `place`.
- `pb.cs.document.event` — `question_id`, `contact_id`, `payai_settings`

## Checks

- Passed 7 plain-Python tests, 15 Python compilations, 15 XML parses, both translation and format checks, 3 JavaScript syntax checks and `git diff --check`.
- Still needed on the clone — upgrade, database and HTTP suites, competing requests, notifications, asset build, browser tests and Chrome review at desktop and 390 px including contrast, focus and layout. No real provider called.

## Files changed

- `pb_client_setup/controllers/answers.py`
- `pb_client_setup/controllers/requirements.py`
- `pb_client_setup/i18n/id_ID.po`
- `pb_client_setup/i18n/vi_VN.po`
- `pb_client_setup/models/__init__.py`
- `pb_client_setup/models/access.py`
- `pb_client_setup/models/answers.py`
- `pb_client_setup/models/payai.py`
- `pb_client_setup/models/plan.py`
- `pb_client_setup/models/reader.py`
- `pb_client_setup/models/reading.py`
- `pb_client_setup/models/review.py`
- `pb_client_setup/models/usual.py`
- `pb_client_setup/static/src/answers_page.js`
- `pb_client_setup/static/src/plan.js`
- `pb_client_setup/static/src/plan.xml`
- `pb_client_setup/static/src/review.js`
- `pb_client_setup/static/src/review.xml`
- `pb_client_setup/static/src/setup.scss`
- `pb_client_setup/tests/__init__.py`
- `pb_client_setup/tests/test_document.py`
- `pb_client_setup/tests/test_payai.py`
- `pb_client_setup/tests/test_payai_reader.py`
- `pb_client_setup/views/answers.xml`
- `docs/handovers/clientsetup/SELFSERVE_S4_REPORT.md`

## Send-back 1

M1, M2 and S1–S11 are addressed locally. **Database and browser checks remain open.** No version, route, model, field or ledger changes. No commit, push or deployment.

### What leaves the site

Every provider call includes instructions and language. Text is masked locally.

| Action | Sent | Kept on site |
| --- | --- | --- |
| Explain | Question, help, example, choices, country code and staff range | Exact count, question code, answers and files |
| Follow-up | Same context plus one checked line | Earlier messages and files. No follow-up is saved. Over one-third masked stops sending. |
| Fill | Area ID and name, question code and wording, field and choice keys and labels, source keys, permitted shared and question file text | Answer text, other attachments, notes, chats, filenames and locations |
| Focused `/client-setup/read` | Fill scope plus eligible answer and clarification. Target code and options only when supported. | Other answers, unrelated attachments, notes and chats |
| Read everything | Area IDs and names, supported question codes, wording and options, source keys, eligible shared and question files, chats, call and Notepad titles and text, embedded picture text, answered IN-16 words | Other answers and standalone pictures |
| Own words · `pack_read` | Words, question, code, step and field keys, choices, steps and permitted previous values. Prior approval mode only. Payday accepts date phrases only. | Files, other questions, current approval paths and approver IDs |
| Ask the team | If mail is configured, addresses, generic notice and Review link when waiting starts | Message, question, client name and replies |
| Usual choice, draft decisions, close, settings and cache hits | Nothing | Everything |

- No provider receives original files, Start-pack pay, people or calendar uploads, private question files or team messages. Private questions still have explanations. Pending staff names help mask text locally.

### Decisions and regression findings

- Names are compared across accent, case, spacing and order changes. Unfamiliar capitalised phrases are hidden unless every word is recognised. The proof check uses the exact positions recorded during masking.
- Long numbers, identifiers, phone numbers and marked amounts are hidden. Dates, percentages and small rule numbers stay readable. An unmarked number of up to six digits can still be a pay amount. A short, unfamiliar single name may also remain.
- Staff ranges are 1–50, 51–200, 201–1,000 and over 1,000. The smallest range includes an empty staff list.
- Extraction runs before locking. Access, settings, revisions and sources are checked again. Question files go first. Oversized files are named and skipped whole. Unusable provider replies cost one read. Failed calls are refunded.
- List drafts restore source names. A hidden amount prompts manual entry. Closing leaves the answer untouched. Using a draft preserves file access. Each contact can send ten messages a day across questions.
- **Style compilation — code.** Kept the checker’s quoted minimum height and added a standalone guard. **Hidden result — likely the failed style build.** The usual result already has a hidden rule. Empty PayAI results now collapse too. Browser confirmation is pending.
- **Both guided reopen failures and three Fill failures — code.** Three proof callers supplied an incomplete label list. The missing `own` key could stop page rendering before the helper found a sign-in token. Fixed the callers and kept the existing helper and assertions.
- **Reservation cleanup — test.** Reused an existing company. Cleanup removes only the test’s read rows, question and any plan it created, in that order. The five excluded failures were left alone.
- Removed three unused translations per language. The two remaining “AI service” entries still have active source text.

### Verification

- Passed 14 standalone tests, Python compilation for 76 files, 15 XML parses, both translation and format checks, three JavaScript syntax checks and `git diff --check`. No real provider calls.
- Not run here — database upgrade, the 935-test rerun, the 19 PayAI database and HTTP cases including mail and competing requests, server style compilation and asset builds, browser unit tests or Chrome walkthroughs. Neither Python installation has `sass` and a local package install found no compatible build.

### Files changed in this round

- `docs/handovers/clientsetup/SELFSERVE_S4_REPORT.md`
- `pb_client_setup/controllers/answers.py`
- `pb_client_setup/i18n/id_ID.po`
- `pb_client_setup/i18n/vi_VN.po`
- `pb_client_setup/models/answers.py`
- `pb_client_setup/models/collection.py`
- `pb_client_setup/models/payai.py`
- `pb_client_setup/models/reader.py`
- `pb_client_setup/models/reading.py`
- `pb_client_setup/static/src/setup.scss`
- `pb_client_setup/tests/test_payai.py`
- `pb_client_setup/tests/test_payai_reader.py`
- `pb_client_setup/views/answers.xml`


## Send-back 2

**Built and checked locally. Database and browser checks remain open.** No change to the module version, routes, models or fields. No commit, push or deployment.

Masking was reworked. PayAI skips tables and lists of people or pay. The person reading the file can see what was skipped. See the reader tests.

### Fill and the question page

- This replaces the earlier Fill row. The request contains the language, the question, the allowed answer format with labels, temporary document labels and permitted text. The site matches labels to records. The prompt and the reply check use the same format.
- Fill supports text, simple choices and lists, time windows, overtime rates and limits, and selected leave fields. The leave fields cover who can enter leave, units, days per year, service steps, balance limits, past dates and documents. Other guided editors, including late arrivals, keep Explain only. Drafts must pass the evidence check without the editor adding values.
- The card shows remaining reads and keeps saved explanations available at the limit. It has a retry button and keeps draft actions outside the scrolling text. Message times use the reader’s time zone. Daily counts use the company calendar’s time zone, then the company contact’s time zone, then UTC.
- A busy plan lock gets one retry. A provider call is never repeated for a lock retry. The Files page and the administrator’s Plan screen have updated guidance.

### Performance and checks

| Check | Result |
| --- | --- |
| AP-17 page reads before | 226 in the supplied run. The existing test requires fewer than 225. |
| AP-17 page reads after | Unmeasured here. The card now shares one settings and usage check and reuses the page’s usual choice. The database test still logs the count and enforces the original budget. |
| Local file timing | Five runs on an invented 600-row workbook with 59,399 characters. Median extraction took 34.8 ms and screening took 194.4 ms, both before the plan lock. A cache lookup took 0.009 ms. These figures exclude database work, preparing the company vocabulary, the provider and page rendering. The full request time still needs a database run. |
| File reuse | Each worker holds up to 12 file results for five minutes. Access is checked again. The key includes the database, plan, reader, language, file version, content checksum and local reading rules. |
| Passed locally | 27 plain tests in 1.107 seconds. Compiled 119 Python files, parsed 15 XML files and all eight vocabulary files, checked JavaScript syntax and both translation files for duplicates and format errors. The diff check passed. |
| Written but not run | The 29 database and HTTP cases in `test_payai.py`, including the question bank, translated card, daily reset, cache, retries and competing requests. The document regression and page budget tests also need the database. |
| Other checks not run | Module upgrade, full database suite, server stylesheet and asset builds, browser tests, Chrome walkthrough, layout measurements and contrast checks. No database or browser was available here. No real provider was called. |

### Files changed in this round

- `docs/handovers/clientsetup/SELFSERVE_S4_REPORT.md`
- `pb_client_setup/controllers/answers.py`
- `pb_client_setup/data/reading/` — `ID.json`, `IN.json`, `KH.json`, `MY.json`, `PH.json`, `SG.json`, `TH.json`, `VN.json`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `answers.py`, `fill.py`, `payai.py`, `reader.py`, `reading.py`
- `pb_client_setup/static/src/` — `answers_page.js`, `review.xml`, `setup.scss`
- `pb_client_setup/tests/` — `test_document.py`, `test_payai.py`, `test_payai_reader.py`
- `pb_client_setup/views/` — `answers.xml`, `requirements.xml`

## Send-back 3

Only known words and rule numbers are sent. See the tests in `pb_client_setup/tests/test_payai_reader.py`.

`models/reader.py` is 68 lines shorter, down from 775 to 707.

All 38 plain tests passed in 0.811 seconds. The three dictionaries matched a fresh build. Checks passed for 120 Python files, 15 XML files, five JavaScript files, eight country files and both translation files. The diff check passed.

The database and browser were unavailable. The module upgrade, database and HTTP tests, page query count, server asset build, browser walkthrough, layout and contrast checks were not run. No real provider was called. The version remains 19.0.20.0.12. No commit, push or deployment was made.

## Send-back 4

Only known words and rule numbers are sent. See the tests in `pb_client_setup/tests/test_payai_reader.py`.

All 50 plain tests passed in 1.839 seconds. No names remained in the 200 invented staff rows. Each of the six sample handbooks kept at least 97.5% of its words and all its rule numbers. The tests used Word files and simulated PDF text.

The three dictionaries matched a fresh build. The changed Python files compiled, the country files parsed and the diff check passed. No real provider was called. Database, HTTP and browser tests were not run. The version remains 19.0.20.0.12. No commit, push or deployment was made.

## Task 3

Built locally on `selfserve-s4j`. Only full administrators in the selected company can use pay help before launch. No new HTTP route. The pay review calls `pb.cs.plan.pay_file_help`.

- **Ask PayAI about these columns** appears under **Columns** once the draft flags undecided pay roles for the open file. **Use this** or the usual selector changes one role. The suggested standard item is a guide only.
- **Explain this difference** uses short translated sentences for the reason and an offered fix. PayAI cannot add a fix. A comparison uses the open month if affected, otherwise the newest affected month.
- Both use the shared daily limit, refund, timeout and lock rules. Every send gets a preview. Approval expires after ten minutes or one use. The last five sends show on the page. The read record keeps the file reference, mode, user, time, size and keyed digest. Neither message is saved.

| Action | Sent after approval | Kept here |
| --- | --- | --- |
| Columns | Screened headings, kinds, formulas, fixed labels, counts, target columns and choices | Original files, names, private columns, notes, fixed values and staff numbers |
| Difference | Same file information, cause, draft calculation where available and offered fix choices | Individual gaps, replies and exception notes |

Both include instructions in the reader’s language. **Include pay figures** allows a shuffled sample of up to 20 matched people. No sample goes out for groups below five. Dates stay here. Check the preview before sending.

### Checks

- Passed 171 plain tests — 10 pay help, 50 question reader and 111 pay reader. Also passed 138 Python compilations, 16 XML parses, JavaScript syntax and simulated actions, both translation checks and whitespace checks.
- Not run — database upgrade, four new database cases, actual query counts, competing requests, asset build, browser and layout checks. No real provider call, ledger entry, version change, commit, push or deployment.

### Files changed under `pb_client_setup`

- `models/{__init__,pay_help,pay_package,pay_read,pay_reader,pay_replay,reader,reading}.py`
- `static/src/{pay_review.js,pay_review.xml,review.xml,setup.scss}`, `views/start_pack.xml`
- `i18n/{vi_VN,id_ID}.po`
- `tests/{pay_package_cases,test_pay_read,test_payai_reader}.py`

### Task 3 follow-up

The preview now checks how the file or draft calculates pay before including figures. It counts columns with no figures in the final sample. Both settings use stricter checks for names and numbers in formulas. PayAI can return JSON in a code block. Replies still have to pass the local checks. The wording is updated in all three languages.

Some genuine amounts can resemble codes. A name that is also an ordinary word can block a useful suggestion. The small-file preview test now expects empty rows in the optional setting.

The question tests now check that a retired editor stays blocked when its heading matches a given name. Table tests use a separate row of evidence because punctuation and negative wording in the field labels changed the meaning of the old sample. The evidence checks are unchanged.

The daily message limit now counts completed sends for each sign-in and plan using the company day recorded at sending. The old check compared event timestamps with a separately calculated midnight. The exact cause of the earlier database result remains unconfirmed.

All 215 plain tests passed across pay help, question reading, pay files and draft rules. Separate local checks covered six question formats and the message limit with simulated records. Python, XML, both translations and whitespace checks passed. No database, browser or provider checks ran. The database cases still need a rerun. No commit, push or deployment.

### Task 3 follow-up 2

**Include pay figures** now has the same name on the settings page, in the preview and in both histories. The preview checks each draft total against the selected month. At least five people and 80% of the matched group must agree. Only matching rows contribute amounts. If no total qualifies, the preview explains why the figures are missing.

I compared the previous and current builders on six invented workbooks. Each had 20 people, six money columns and one hours column. I used the same data twice per country, first with formulas and then with the calculated amounts entered as numbers. The table counts money columns with at least one value in the preview.

| Sample | Formulas before | Formulas now | Typed before | Typed now |
| --- | ---: | ---: | ---: | ---: |
| Singapore | 6 | 6 | 5 | 6 |
| Vietnam | 1 | 6 | 1 | 6 |
| Indonesia | 1 | 6 | 1 | 6 |

The previous formula previews also included hours in all three countries. The new previews left hours out and included basic pay in all six files. Missing amounts, hidden rows or complex calculations can still leave a genuine total unconfirmed.

An ordinary word shared with a name can now appear in a reply. The name check still covers full names and distinctive capitalised names. A refused pay reply restores the read before the remaining balance is shown.

All 216 plain tests passed. Python, XML, both translations and whitespace checks passed. Refunds were checked with simulated records. No database, browser or real provider checks ran. No commit, push or deployment.

## Send-back 5

PayAI keeps more of the wording and numbers in leave tables. Fill can still offer the leave types it can read safely. It checks that a draft uses an option it offered and that the quoted rule supports the answer.

All 58 plain tests passed in 3.316 seconds. The diff check passed. These tests used sample data and stand-ins for the leave questions. No real provider was called. Database, HTTP and browser tests were not run. The version is unchanged. No commit, push or deployment was made.

## Send-back 6

PayAI now checks dates even when table headings are missing. This can also hide dates in older policy documents. It checks more names and keeps age limits and leave counts where the rule is clear. Fill can read leave totals in tables with notes. It skips a draft when the quoted text does not support the annual amount.

All 64 plain tests passed. The tests used sample Excel and Word files, simulated PDF text and sample leave questions. The diff check passed. No real provider was called. Database, HTTP and browser tests were not run. The version is unchanged. No commit, push or deployment was made.
