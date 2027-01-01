# Self-service set-up · Stage 1

## Task 1 · Bands and question order

Implemented locally in `pb_client_setup` version `19.0.19.0.0`. All 353 questions have a band and a file source where applicable. Plan shows the four stored bands. Answers and View all questions show three groups. The approvals table stays first.

“Can wait” opens for the current question and stays out of progress totals. Previous and Next visit these questions after the main list, in topic order. Their position is relative to their topic. The welcome page still offers Start when only optional questions remain. No live settings changed.

### Checks

- All 353 entries matched the JSON. The new checker rejected four simulated errors. Existing question fields were unchanged.
- Both before and after the change, all 20 question bank checks and 15 setup pack checks passed.
- Offline checks passed for ordering, counts, blocked rows, list and dialog rendering, welcome, Vietnamese and Indonesian label loading, saved folds and older saved positions. Python, XML, JavaScript, style compilation and whitespace checks passed. Calculated minimum contrast was 7.39 to 1 in light mode and 6.55 to 1 in dark mode.
- **Open** — server access was blocked. The upgrade, installed data, signed-in navigation and Chrome tests remain unverified. Chrome also denied opening the local mock-up, so I read its source. No browser measurements or visual review at 390, 768, 780, 1280 or 1440 px. No screenshots created.

### Files changed

- `__manifest__.py`, `data/{questions,more_questions}.xml`, `models/{plan,answers,ongoing}.py`, `controllers/answers.py`
- `views/{answers,welcome}.xml`, `static/src/{answers_page.js,plan.js,plan.xml,setup.scss}`
- `i18n/{vi_VN,id_ID}.po`, `tests/test_guided_client.py`
- `docs/handovers/clientsetup/check_question_bands.py` and this report

### Ledger notes

- **SS1** — Old saved positions use topic numbers. Nested folds now use separate keys so they cannot shift those numbers.
- **SS2** — Zero counted questions can still mean someone has questions to answer. Keep invitations and Start available.

No unverified facts from later tasks were needed. No commit, push or deployment.

## Task 2 — Start pack

Built the five Start pack cards, company templates, private uploads, column matching, row checks, merge choices, one confirmation, administrator review and Undo. Version `19.0.19.1.0`. The single public write method takes only the upload number, revision and action. It checks the reader and company, then uses the saved preview and choices. No Task 3 answers were created. The filled count stays at zero.

### Checks

- Registered 17 tests covering checks 1–13, staff roles, rollback, retained files and earlier employee details.
- Passed offline checks for three-language workbook round trips, 5,000 and 5,001 rows, credentials, column matching, calendar dates, overnight and incomplete shifts. With simulated records, the 120-person preview and repeat check agreed. Loop, duplicate, missing department and seat checks passed.
- Rendered five page states offline. Verified 180 translation terms in both languages, five route declarations, Python, XML, JavaScript, styles, whitespace, 353 band mappings, 20 question bank and 15 setup pack checks.
- **Open for the orchestrator** — no database or Chrome access. I could not run the upgrade, the 17 database and HTTP tests, actual mail and contract counts, saved results, Undo, Excel itself or Chrome layout and contrast checks. No screenshots.

### Findings and ledger

- **SS3** — `hr/models/hr_employee.py:1341–1385` creates work contacts. The quiet creation path skips channel subscriptions and onboarding notes. No invitation or mail found in the inspected overrides. Installed automation still needs testing.
- **SS4** — `pb_workforce_setup/models/setup.py:116,300` accepts H:MM or HH:MM. Overnight shifts work. Blank times stay blank until supplied.
- **SS5** — `pb_orgchart/models/pb_orgchart.py:92,495` includes active employees without contracts and follows their manager.
- **SS6** — `hr/data/hr_data.xml:5,194` seeds Administration with an employee. `pb_tenants/models/service.py:834` copies the template. Check actual headcounts before archiving.
- **SS7** — Pay files bypass text indexing. Six current files are allowed. Removed uploads remain in administrator history. Workbook safety limits include eight sheets and 128 columns.

### Files changed

- `pb_client_setup/__manifest__.py`, `models/{__init__,access,plan,review,start_pack,start_files,start_people,start_changes}.py`, `controllers/{__init__,welcome,start_pack}.py`
- `security/{access.xml,ir.model.access.csv}`, `views/{welcome,start_pack}.xml`, `static/src/{review.js,review.xml,setup.scss}`, `i18n/{vi_VN,id_ID}.po`
- `tests/{__init__,test_document,test_start_pack}.py` and this report

No commit, push or deployment.

## Task 1 · round 1 corrections

On live sites, due reviews and changed settings in “Can wait” now count on the welcome page, in reminders and in “Next question to check”. Ordinary optional questions still stay out of that work list.

- The fold, position line and welcome card count only questions the reader can open. Blocked questions stay visible. An optional-only topic shows “N can wait” alone.
- The Plan headline uses welcome totals, including before a main contact is chosen. The editing list stays complete.
- Plan and live progress use the display-band helper. The left list uses styled labels and the dialog keeps its heading order. Blocked browser storage no longer stops the page script.
- Added tests for live review reminders and navigation, blocked and delegated questions, optional-only topics, the Plan headline, old list positions, denied storage and visible wording. Updated heading and translation assertions.

### Checks

- Passed offline checks for all 353 band mappings, 20 question bank tests and 15 setup pack tests. Python, XML, JavaScript syntax and whitespace checks passed.
- Rendered the list, dialog and welcome card offline. Checked live work selection with sample statuses, old and nested saved positions and blocked storage in Node, the wording scan and Vietnamese and Indonesian label loading.
- The sandbox cannot reach the database or Chrome. The installed tests, actual reminder queue, signed-in navigation, browser unit tests and visual checks remain for the orchestrator.

Version stays at `19.0.19.1.0`. Task 2 was left unchanged. No Task 3 work, commit, push or deployment.

## Task 2 · round 1 corrections

Addressed items 1–18. Version stays at `19.0.19.1.0`.

- Replacing a People or Calendar file now saves the previous file’s status before inserting its replacement. Staff numbers keep their spelling. The preview counts blank badges and flags duplicate, archived or already-used numbers without identifying another company.
- Edited templates skip the keys and example. Missing headings, long cells, formulas without saved results, ambiguous dates and conflicting matches have row or column guidance. Saved formula results are read without running formulas.
- Shared levels are reused. “Will change” shows counts and up to five names per setting. Manager changes preserve the coach and existing leave and expense approvers.
- Remove choices start empty in storage. The page remembers choices after a refusal. Staffed branches and parents of retained departments are protected. Undo ignores routine nightly updates and identifies blockers with counts.
- Staff see the company on both screens. Review downloads and Undo use the reviewed company. The live review keeps downloads and confirmation details without Undo.

### Database run findings

The payroll add-on defines contract types without `code` or `country_id`. Both are now optional. The failed upload reached the same lookup path. That explains a likely cause of the 500, but the log has no server traceback for that request. Corrected both invalid badge fixtures and the test comparing a library record with its attachment.

### Checks

- Expanded the Start pack suite from 17 to 34 tests and added a browser test for Undo’s company selection.
- Passed offline workbook checks in three languages, preview checks with simulated records, confirmation rendering, the Undo call in Node, translation loading, syntax and whitespace checks, 353 band mappings, 20 question bank tests and 15 setup pack tests.
- The sandbox cannot reach the database or Chrome. The upgrade, installed database and HTTP tests, real nightly job and Undo, and browser checks remain for the orchestrator.

No Task 3 work, commit, push or deployment. No other agents started.

## Task 3

**The remaining Task 2 failure was a fixture error.** The test put “Ignored” in the manager column. Reproduced that reading offline, then added the missing blank manager cell. Manager matching is unchanged.

Reading People and Calendar files now proposes five answers. Confirming People adds up to six checked answers, including a private copy of the employee list. All values use the normal answer cleaners. A failed check points to the upload row. A failure during confirmation rolls back record creation.

The client sees the source, check status, **Looks right** and **Start empty instead**. The existing file mark controls confirmation. Replacements also compare the original and current value keys. The review identifies records created by Start pack and blocks unchecked settings. The question band and progress count use the same eleven destinations.

### Findings

- **SS8** — Contrary to FACTS 4.1, the installed registry maps shifts to the guided Shifts pack. It requires `break_minutes` and both times. Incomplete shifts stay in the upload with a note. No times or breaks are guessed.
- **SS9** — Writing a value also changes `current_value_key`. A saved copy of the original key protects edits even when the file mark remains current.

### Checks

- Added and registered 11 database and HTTP tests. Adjusted earlier expectations for answer creation and the narrower question band.
- Passed offline checks for eleven answer shapes using real cleaners and simulated lookups, replacement protection, row errors, eight rendered control states, unchanged saves in Node, both translations, syntax and whitespace, 353 mappings, 20 question bank and 15 setup pack tests.
- Could not run the upgrade, installed tests, HTTP walkthrough or Chrome checks in this sandbox. These remain for the orchestrator.

### Files changed

- `pb_client_setup/__manifest__.py`, `models/{answers,plan,review,start_fill,start_pack}.py`, `controllers/{answers,start_pack}.py`
- `views/{answers,start_pack}.xml`, `static/src/{answers_page.js,review.xml}`, `i18n/{vi_VN,id_ID}.po`
- `tests/{__init__,test_guided_client,test_start_fill,test_start_pack}.py` and this report

Version `19.0.19.2.0`. No commit, push, deployment or other agents.

## Task 2 · round 2 corrections

Addressed M1–M2, S2–S4, N1–N6 and W1–W9. Version stays at `19.0.19.2.0`. Task 3 is unchanged.

- Undo checks editable fields and files, including permits and photos. It removes unchanged records created during confirmation before removing people. Later work blocks Undo.
- Staff numbers match across case and surrounding spaces. Active rehires and active jobs take priority. Only badges are checked across companies. Archived teams count when protecting a parent.
- Template detection uses the first 15 rows and the 60% rule. Changed examples stay. Calendar sheets work independently. Unused columns still get the credentials check.
- Remove starts unticked. The page keeps earlier confirmation details and file column order. Updated totals, dates, manager names, calendar guidance, welcome counts and the narrow screen layout.

### Findings and decisions

- **SS10** — The holiday module blocks deletion until its holiday link is cleared. Undo clears it only on verified automatic lines. Older confirmations without a file snapshot require administrator review.
- **SS11** — Configure showed its own selection hint on load. The upload block did not trigger it.
- **SS12** — Manager links are batched by manager. When a manager has a login and the group mixes blank and chosen leave approvers, separate batches prevent automatic approval changes.

### Checks

- Expanded Start pack from 34 to 48 tests. Added a Configure browser test. The three protection tests reach the final department check, check refusal before download and exercise nightly writes without skipping.
- Passed offline checks for seven workbook tests, 18 translated workbook variants, remapping, simulated matching with 5,000 rows, 206 messages per language, syntax, Sass, whitespace, 353 mappings, 20 question bank tests and 15 setup pack tests.
- The sandbox cannot run the upgrade, installed database and HTTP tests, browser tests or Chrome walkthrough. These remain for the orchestrator.

### Files changed

- `pb_client_setup/models/{start_changes,start_files,start_pack,start_people}.py`, `controllers/start_pack.py`
- `views/{start_pack,welcome}.xml`, `static/src/{review.xml,setup.scss}`, `i18n/{vi_VN,id_ID}.po`
- `tests/{test_guided_client,test_start_pack}.py`, `static/tests/review.test.js` and this report

No commit, push, deployment or other agents.

## Task 3 · round 1 corrections

Addressed M1–M3, S1–S9 and D1–D3. Version stays at `19.0.19.2.0`.

- Large People answers keep 599 entries and a final count. If the answer cannot fit, the file keeps the data and Start pack explains why.
- Analysts can check answers or start empty. Confirmation fills missing answers when a different contact uploaded the file.
- Undo withdraws unchanged fills and their answer-owned file copies. Edited answers stay with a warning. Corrected files refresh untouched created answers. Missing columns clear untouched unchecked fills.
- Cost centre errors point to workbook rows. Company conflicts skip the answer. Late groups use departments where safe and group the remaining names.
- Reporting lines show country names and leave HR contact empty for checking. Unchecked answers count as outstanding. Requirements show what the People file set.

### Findings

- **SS13** — The client fixture already used the guided-client group. Direct test authentication bypassed the interactive login required by the client account. The test now checks the account type and submits the login form.
- **SS14** — The employee list has an empty answer value. Revision, file identity and checksum checks protect corrections. Fills predating these snapshots are preserved when unchanged status cannot be proved.

### Checks

- All five handover scripts passed. Approval wording covered 63 routes, bands covered 353 questions, and the question bank, released answers and setup packs passed 20, 21 and 15 tests.
- Offline checks passed for 700-row answers, late groups, cost centre errors, replacement guards, six messages in both languages, syntax and whitespace. These used simulated records.
- Discovered 27 Start fill tests. The sandbox could not run the upgrade, database and HTTP tests, or Chrome walkthrough. These remain for the orchestrator.

### Files changed

- `pb_client_setup/models/{answers,document,review,start_fill,start_pack}.py`, `controllers/answers.py`, `views/{answers,start_pack}.xml`
- `pb_client_setup/tests/test_start_fill.py`, `pb_client_setup/i18n/{vi_VN,id_ID}.po`
- `docs/handovers/clientsetup/check_released_answers.py` and this report

No commit, push, deployment or other agents.
- Test run 4 — Fixed the shared cause of three errors. Ambiguous dates now show both possible dates in English when the user has no language set.
- Added an upload regression test for a client without a language. Offline People, Calendar and column matching checks passed. The database run remains with the orchestrator.

## Final batch

Completed F1–F6, N1–N4 and B1–B6. The reader handles mixed headings, blank rows and dates with equal day and month. A job clash keeps the people import and flags the skipped answer. Checking an unchanged reporting line preserves its file source.

Undo works newest first. It restores missing answers from the earlier confirmation, protects client edits and later work, refreshes pending counts and shows who removed what and when. Configure names unchecked files. The client page updates the answer status, buttons and topic count together. Updated the Start pack wording and layout in all three languages.

### Checks

- All five handover scripts passed. They covered 63 approval routes, 353 question mappings, 20 question bank tests, 21 released answer tests and 15 setup pack tests.
- Five workbook cases passed offline using the real reader. The job cleaner accepted a valid title and refused 129 characters. Both languages passed 37 translation checks each. Python, XML, JavaScript syntax and tracked whitespace passed.
- Added database, HTTP and browser tests. I could not run those suites or walk the screens in Chrome in this sandbox. The orchestrator still needs to verify them.

### Ledger

- **SS15** — Quiet employee creation skips holiday timesheets. The import calls the installed holiday generator for new employees in this company. Undo compares later holiday lines with the generator’s values and checks their edit history.
- **SS16** — Notes, activities and approval requests can point to a record by model and number. Undo checks these links separately.

### Files changed

- `pb_client_setup/models/{answers,review,start_changes,start_files,start_fill,start_pack}.py`, `controllers/answers.py`, `views/{answers,start_pack}.xml`
- `static/src/{answers_page.js,review.xml}`, `static/tests/review.test.js`, `tests/test_start_{fill,pack}.py`, `i18n/{vi_VN,id_ID}.po` and this report

Version remains `19.0.19.2.0`. No commit, push, deployment or other agents.

## Closing fixes

1. Undo no longer tracks or compares holiday timesheet lines. It ignores their old snapshots and removes the current holiday-linked lines for people created by the file. Ordinary timesheets still block removal.
2. Holiday generation, restoring earlier answers and refreshing a pending file each have their own savepoint. Failures are logged with the upload ID. Database concurrency errors still trigger a retry. Missing records leave the affected answer empty. Pending fills refresh only unchanged, unchecked answers.
3. A row above client headings must have at least three recognised headings or keys covering at least 60% of its non-empty cells.
4. “Looks right” keeps “From your People file · checked” after reload. Both labels already have verified vi_VN and id_ID entries.

### Removed functions

- Removed `_later_holiday_lines` and its comparison with generated values.
- Replaced the test helpers `make_line` and `with_holiday` with `make_attachment` and `with_attachment` for ordinary dependency checks.
- Replaced `test_10_later_holiday_undo_protects_edits` with `test_10_later_holiday_lines_go_with_the_employee` to reflect the new rule.

### Checks

- All five handover scripts passed. They checked 63 approval routes, 353 question mappings, 20 question bank tests, 21 released answer tests and 15 setup pack tests.
- Nine offline workbook cases passed. Isolated checks passed for missing records, error handling and retry behaviour. Python, XML, translations, version and whitespace checks passed.
- Added database and HTTP regression coverage. I could not run those suites or Chrome in this sandbox. They remain for the orchestrator.

**SS17** — Supersedes SS15’s comparison rule. Saving holiday dates can replace timesheet rows even on a rename.

Changed `pb_client_setup/models/{start_changes,start_files,start_fill,start_pack}.py`, `views/answers.xml`, `tests/test_start_{fill,pack}.py` and this report. Version remains `19.0.19.2.0`. No commit, push, deployment or other agents.

## Last screen fixes

1. Autosave removes both file actions and updates the status and topic count in place. “Start empty instead” clears the editor and leaves the question unanswered. The next save updates the count. “View all questions” has no topic totals.
2. The matching list and choices mark Staff number, Full name and Department with a star.
3. Clients and administrators now see the same file states. The client sees the previous replaced file’s name without a download link.
4. A valid Calendar file shows “Read · answers filled for you to check” on both screens.
5. Fixed the late-arrival preview for one person, the one-person plan limit and the one-question totals on Welcome and Plan. Checked Vietnamese and Indonesian entries.

### Checks

- All five handover scripts passed. They covered 63 approval routes, 353 question mappings, 20 question bank tests, 21 released answer tests and 15 setup pack tests.
- Isolated JavaScript checks passed for autosave and starting empty. Python imports, JavaScript syntax, XML, stylesheet compilation, translations, version and whitespace checks passed.
- Added or extended tests for the screens and counts, including a browser test that checks the same page stays open. I could not run the database, HTTP or Chrome tests in this sandbox.

**SS18** — The standalone Answers script used only the module version as its browser cache key. I changed its URL so a browser requests the updated script. The module remains at `19.0.19.2.0`.

### Files changed under `pb_client_setup`

- `controllers/answers.py`, `models/{roster_people,start_pack,start_people}.py`, `views/{answers,start_pack,welcome}.xml`
- `static/src/{answers_page.js,plan.xml,setup.scss}`, `static/tests/review.test.js`
- `tests/test_{roster_packs,start_fill,start_pack}.py`, `i18n/{vi_VN,id_ID}.po`

Also updated this report. No commit, push, deployment or other agents.
