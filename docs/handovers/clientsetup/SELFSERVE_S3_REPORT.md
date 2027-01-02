## Stand-alone parts

All 36 tests passed. The reader and number matching work locally without a database. They make no changes to pay. Only invented Orchid Works files were used, all in memory.

- `pb_client_setup/models/pay_reader.py` documents the result of `read_pay_file(data, filename, sheet=None)`. It keeps Excel row numbers and column letters, the most common original formula and its row-relative form. It lists alternative sheets. Only share counts and problem sentences with ordinary contacts.
- `docs/handovers/clientsetup/make_pay_samples.py` and `pb_client_setup/tests/pay_reader_cases.py` cover titles, merged headings, department totals, hidden and blank columns, text amounts, signatures, several months, three languages, private columns, formula changes, typed overrides and limits.
- `pb_client_setup/models/pay_fit.py` and `pb_client_setup/tests/pay_fit_cases.py` cover every requested rule shape, rounding, 5% errors, random amounts and using reader rows directly. Align columns across months, add a month to each row and pass eligible inputs and headings to `suggest_rule`. It uses the existing comparison and rounding functions. Suggestions need at least 95% of all pay rows. Missing amounts count as misses.

### Limits and choices

- Excel and UTF-8 CSV only. No PDF, older Excel files, recalculation or external lookups. The reader checks a 20-second budget between operations. Limits are 10 MB uploaded, 100 MB unpacked, 20 sheets, 300 columns and 5,000 people per sheet.
- Pick one table and one month at a time. Separate stacked tables for review. Side-by-side tables, unfamiliar headings and ambiguous number formats need manual checks. Privacy depends on recognisable labels. Unheaded amounts are omitted and flagged.
- Unlabelled totals need two non-zero sums and no complete staff-number and name pair. Ambiguous totals stay unassigned. Fixed amounts are copied only from above the headings. Names must point to one cell or range.
- Up to 30,000 rows and 300 inputs. Estimate rules from up to 96 rows. Try sums and differences on the first 12 inputs. This can miss a rule. Every suggestion is checked on all rows.
- No database, screens, translations, rule conversion, release or ledger changes in this run.

### Local results

From `pb_client_setup/tests`:

```text
python3 -m unittest pay_reader_cases
Ran 20 tests in 1.028s

OK

python3 -m unittest pay_fit_cases
Ran 16 tests in 2.214s

OK
```

## Send-back 1

**75 tests passed.** These results and limits replace the first run above. Only invented files were used. The original code produced 34 failures and six errors on the expanded checks before the fixes.

### What changed

- **A1–A10.** Read bilingual and split headings, deep title blocks, exports without formulas and monthly sheets. Count filled columns, try the plain loader if needed, recognise more totals and explain unsuitable files. Pick the largest table and flag smaller ones. Similar people tables need review.
- **B1–B10.** Keep doubtful people, separate neighbouring tables, hide private numbers and matching formula literals, check separators, count sparse amounts and check named totals against the numbers. Keep competing totals for review.
- **B11–B14.** Distinguish sheet, row and whole-range references. Keep fixed amounts, local rate tables and array formulas. Identify errors by cell and distinguish empty results from missing calculations.
- **B15–B20.** Compare rate errors, including cents. Scale tolerance for small amounts. Check sparse payments separately. Require ten distinct observations and three matched rows on each side of a limit. Treat blank inputs as zero only in sums. Skip duplicate inputs. The old tolerance test now uses 40 distinct rows.
- **Other checks.** Keep unassigned amounts and partial readings. Flag repeated staff numbers, hidden rows, four headings, skipped sheets and untidy CSV. Read elapsed hours and currency labels.

### Choices and limits

Warnings allow review. Problems block replay. The reader checks a 45-second budget between operations. Matching allows five seconds per target and 30 seconds per batch by default. A timeout gives no suggestion.

We do not combine similar tables, guess a person for an unassigned amount or calculate missing Excel results. Each could put the wrong pay against a person. Check ambiguous separators and unfamiliar headings manually. Search remains bounded, so it can miss a rule. The plain-loader retry was tested by forcing a fast-loader failure. The original private workbooks were not rerun.

### Local results

From `pb_client_setup/tests`:

```text
python3 -m unittest pay_reader_cases
Ran 52 tests in 3.393s

OK

python3 -m unittest pay_fit_cases
Ran 23 tests in 4.317s

OK
```

Single runs on this computer, excluding sample generation:

- Reader, 5,000 people × 80 columns including 38 formulas, **15.56 seconds**. All rows and columns read without warnings or problems.
- Matcher, 5,000 rows × 60 columns including one target, **2.31 seconds** with mostly zero inputs and **1.22 seconds** with repeated inputs. Both finished without suggesting a rule for a 92% match.

## Send-back 2

**106 tests passed.** A separate check recovered the exact rate and whole-unit rounding in all 200 invented cases across the five rates in the review. The tests also cover whole amounts and cents with 4% incorrect rows.

### What the next builder can use

- **P1.** Pass the same sheet and the complete `corrections` dictionary to `read_pay_file`. It accepts heading rows, key and name columns, column uses and labels, person rows and totals. It returns the choices and marks corrected items. Impossible choices produce a problem.
- **P2.** The private `review` lists column decisions, every excluded row and its reason, and the first and last three people. The reader's opening documentation defines every field.
- **P3–P4.** Each reading checks the sheet's grand total, headcount, person keys, names and pay arithmetic again. Warnings allow review. Problems block replay. Keep warnings private because they can include amounts. A total that fails the arithmetic check stays unconfirmed.

### Other changes

- Keep pay under misleading headings. Check long numbers for evidence of pay, hide private values and explain exclusions. Preserve unpaid people, displayed keys, merged departments, dates and fixed text. Separate summaries and side tables. Flag unnamed columns and occasional cell errors. Prefer visible sheets. The damaged-sheet test read seven of eight sheets and identified the damaged one.
- Compare how many rows each rule explains. Compare rounded results, prefer short rates and ignore missed rows when scoring errors. Require distinct evidence for variable rules. Explain identical inputs and share the batch time fairly.

### Limits

Only invented files were tested. No real pay files were opened. Unusual layouts still need a person's check. The reader does not transpose pivot sheets, calculate formulas or repair original files. The matcher can miss a rule within its search limits. No screen, database, deployment or translation changes were made.

### Local results

From `pb_client_setup/tests`:

```text
python3 -m unittest pay_reader_cases
Ran 77 tests in 4.221s

OK

python3 -m unittest pay_fit_cases
Ran 29 tests in 19.619s

OK
```

Single runs, excluding sample generation:

- Reader, 5,000 people × 80 columns including 38 formula columns, **16.54 seconds**. All rows and columns accounted for, no warnings or problems.
- Matcher, 5,000 rows × 60 columns including one target, **2.12 seconds** with mostly zero inputs and **1.11 seconds** with identical inputs. Both rejected the 92% match within budget.

## Send-back 3

All 124 local tests passed. I also ran the reviewer's rebuild script on its invented examples. I did not have the full 640-file stress suite. No customer files, database or screens were used. Nothing was committed, pushed or deployed.

### What changed

- The reader checks nearby sums above and below people, recognises more totals and headcounts, and keeps doubtful rows with a warning. It preserves Vietnamese names, joins split names and checks amounts under job headings.
- It reads more currencies, minus signs and Indian grouping. Use `decimal_mark` for ambiguous separators. Use `number_format: "hours"` to read 7:30 as 7.5 hours. Otherwise it stays text.
- Private columns require their own `show_private: true` to reveal them. Formula text and fixed values are screened for private data. Fixed cells on other sheets include the sheet name. The review identifies rows with different formulas.
- Named and chosen totals survive arithmetic warnings. The reader checks net pay per person and compares people with the most suitable total or combined department totals. Grouped warnings keep the details in `review`.
- Payroll headings and formulas help choose the sheet. Named reads list just that sheet. Corrections, formulas and saved values use one table pass. Blank gaps use ranges. Exact repeated headings, adjoining rate tables and the centred earnings example have tests.
- Matching checks up to 400 spread rows before confirming a winner on everyone. Tests cover six distinct days, round thresholds and exceptions concentrated above a pay level.

### Limits

- Check unfamiliar headings, group boundaries and ambiguous amounts. A gap of 1,000 blank rows stops automatic reading. A row choice can bring later data back.
- No formula execution or outside workbook access. Unavailable references warn. Labels and number patterns cannot identify every private value. Keep the reading and review private.
- Sampling and bounded searches can miss rules, especially rare payments. Suggestions still need review.

### Local results

From `pb_client_setup/tests`

```text
python3 -m unittest pay_reader_cases
Ran 91 tests in 8.589s

OK

python3 -m unittest pay_fit_cases
Ran 33 tests in 39.851s

OK
```

Timings exclude sample generation.

- Reader, 5,000 × 80 including 38 formula columns, median of three runs each — **10.47 s** without corrections and **10.29 s** with a column correction. Both readings were **4.95 MB**. All 5,000 people and the final saved amount were verified.
- Twelve sheets of 800 people — **0.23 s** for one named month and **2.04 s** for all months.
- Matcher, all 60 targets × 5,000 people — **2.37 s** with varied amounts, **6.47 s** with mostly zeros and **2.41 s** with duplicate inputs. Each batch returned all 60 verdicts without timeouts.

## Send-back 4

All 139 tests passed. Each of the ten clean payroll samples returned zero warnings. The verifier's rebuild script showed no failed row checks or leaked identifiers. I used invented data only.

### What changed

- Unlabelled totals work in Excel and CSV. An unexpected row failure blocks replay and returns the review so far, including the failed row and unchecked rows.
- Repeated headings need multiple matching cells. The reader checks nearby sums, typical staff codes, running numbers and the size of payments before dropping a possible total. It handles coded department summaries, split names and dashes in position pay. Payroll takes priority over a linked copy.
- Numeric formula operands, fixed caps and bracket limits retain their digits. Private labels and quoted identifiers still trigger masking. I updated earlier account examples to quote the identifiers and label the private fixed cell. The missing-net test now uses a sheet with deductions.
- The reader checks number headings against distinct whole values, formula use and totals. It recognises short currency prefixes and suffixes and unit rows. The opening documentation covers ordered `name_column` lists, forced `number_format: "number"`, failed addresses in `review.number_errors`, and linked inputs.
- Aligned links add a typed input with the source sheet and column. The verifier's timesheet had different staff codes, so the reader warned at the first mismatch and listed all four in review. Matching codes returned the expected hours in a separate test.
- The matcher retries timed-out columns once using the remaining batch time.

### Limits

Checking nearby sums stops after 64 rows in each direction. Running totals also cover longer blocks. A numerical coincidence can still need a person's decision. Links use the same row number and compare available staff numbers or names. They cannot repair reordered sheets. Outside files stay closed.

### Local results

From `pb_client_setup/tests`

```text
python3 -m unittest pay_reader_cases
Ran 105 tests in 12.197s

OK

python3 -m unittest pay_fit_cases
Ran 34 tests in 37.683s

OK
```

Single runs excluding sample generation

- Reader, 5,000 × 80 with 38 formula columns — **8.91 s**, or **8.75 s** with a correction. Both results were **4.95 MB**.
- 5,000 names with positive and negative adjustments — **2.18 s**. All 5,000 people were kept.
- Twelve months of 800 people — **0.19 s** for one named sheet and **2.08 s** for all sheets.
- Matcher, 60 targets × 5,000 people — **2.29 s** varied, **4.73 s** mostly zero, **2.28 s** duplicate inputs. All 60 targets received a verdict in each run.

No commit, push, deployment, database or screen changes.

## Task 1 (database and screens)

Version `19.0.21.0.0` adds the pay month, a private reading and the administrator’s **Check what we read** page. Saving a new month reads the kept file locally. The page shows notes, people, excluded rows, columns and totals. A partial reading can be corrected. No pay data goes to an AI service. This task creates no schemes, payslips, employee records or links to schemes.

### Routes and access

- Existing `/client-setup/start` and POST `/client-setup/start/check` now support `pay_month`. No new HTTP controller route. Contacts see counts and problems within their usual file scope. Before the month is set, the sender can still download their own original. Once set, contacts cannot download it.
- **Check pay files** at `/bizapp/client-setup-pay` calls `pb.cs.plan.pay_review`. Only `base.group_system` and `pb_hr_payroll_base.group_payroll_base_manager` can open it, in the selected company. Live sites close both screens. Private columns show headings only.
- `pb.cs.upload.pay_month` stores the first day, unique among current files for a plan. New `pb.cs.pay.read` keeps one reading per upload. Person rows go into a private attachment without text indexing. No general access to the model. Removing a file removes its reading.

### Decisions

- Corrections keep the author and time separately per sheet. Reading again or switching sheets clears confirmation and person choices. Confirmation records who and when.
- Match active employees by staff number, badge or source reference. Use a unique exact name only without a number. Conflicts stay open. A reviewer can pick someone, leave a row out, undo a choice or check matches again.
- Excluded previews use only staff and name fields. CSV files with zero bytes need saving as UTF-8.

### Checks

- From `pb_client_setup/tests`, `python3 -m unittest pay_reader_cases` ran 107 tests in 10.378s, OK. `python3 -m unittest pay_fit_cases` ran 34 tests in 28.357s, OK.
- Passed Python compilation, XML and translation parsing, translation format checks, JavaScript syntax, offline template compilation and isolated matching and choice checks.
- Unrun here: module upgrade, database and HTTP tests, asset build, browser workflows, layout, contrast and keyboard checks. No commit, push or deployment.

### Files changed

Under `pb_client_setup/`

- `__manifest__.py`, `controllers/start_pack.py`
- `models/__init__.py`, `models/start_pack.py`, `models/pay_read.py`, `models/pay_reader.py`, `models/pay_words.py`
- `views/start_pack.xml`, `views/plan.xml`
- `static/src/start_pay.js`, `static/src/pay_review.js`, `static/src/pay_review.xml`, `static/src/review.xml`, `static/src/setup.scss`
- `i18n/vi_VN.po`, `i18n/id_ID.po`
- `tests/__init__.py`, `tests/pay_reader_cases.py`, `tests/test_pay_read.py`

Also `docs/handovers/clientsetup/SELFSERVE_S3_REPORT.md`.

## Send-back 5

- M1–M3. Safe heading changes keep private columns hidden. Number matches with a different name need a decision before confirmation. Reviewers can search matched pairs, replace a match, leave a row out or undo. Matching by name ignores case, repeated spaces and differences in Unicode spelling. Accents still matter. Former staff count when checking uniqueness and need an explicit choice.
- M4–M7. Remove deletes the workbook and private reading together. A streaming check runs before locking the plan. It allows room for titles and department totals. Other usable sheets can still be read. A generated 8,113,929-byte workbook with 50,000 rows and 20 columns was refused in 0.045 seconds with 54.7 MB peak process memory. Added row and column labels for screen readers, two-company tests and direct download tests for staff, managers and contacts.
- W1–W5. **Check what we read** shows the three main totals, column sums, file totals and differences. Missing formula results get saving instructions. Reviewers see who checked a file and when. Contacts see the check status without staff names, amounts or review notes. Individual notes appear with relevant choices. The pay step explains which files it can read.
- W6–W11. Updated hints, headings, month names, total labels, keyboard access and links from the plan and empty page. Person choices show staff number, department and job when available. The light theme text token against white gives 17.26 to 1 by calculation. Rendered contrast still needs checking.

Files under `pb_client_setup/`

- `models/pay_read.py`, `models/pay_reader.py`, `models/plan.py`, `models/start_pack.py`
- `static/src/pay_review.js`, `static/src/pay_review.xml`, `static/src/plan.js`, `static/src/plan.xml`, `static/src/setup.scss`
- `views/plan.xml`, `views/start_pack.xml`, `i18n/vi_VN.po`, `i18n/id_ID.po`
- `tests/pay_reader_cases.py`, `tests/test_pay_read.py`

## Task 2

Administrators and Payroll Managers can use **Build draft** on **Check what we read**. Only current, confirmed months with matched rows qualify. If any rows are unmatched or left out, the reader checks the column types and formulas again using just the matches. Changes to the staff list that affect matches require another check.

The page accounts for each column. Reviewers see different months, hand entries, missing rules and suggestions with match counts. They can choose a pay role or accept a suggestion. A suggestion alone changes no rule. **Build again** replaces an untouched draft. After edits it asks before making a second draft and keeps the first.

### Storage and decisions

- `pb.cs.plan.pay_draft_id` links to private `pb.cs.pay.draft`. Fields are `plan_id`, `config_id`, `sources`, `account`, `fingerprint`, `revision`, `reviewed`, `built_by` and `built_at`. The account keeps source columns by month, rule links, typed row numbers, pay roles and evidence.
- `pay_review` adds build, copy, role and accept. Plan methods are `_pay_sources`, `_verified_rows`, `_source_data` and `_draft_page`. Draft methods are `_build`, `_changed`, `_change` and `_summary`. No new route.
- The engine stores a draft `hr.formula.config` with `cs_pay_private`, standard rules and rate tables. Record rules limit access. `_check_pay_draft_state` blocks activation. The rule converter suppresses debug output for private conversions.
- Repeated headings match in order within the same source and use. Newest formulas win. Only proven progressive tables become brackets. A simple rate lookup stays an input. The number search has 20 seconds overall and up to five per column.
- Task 3 still needs replay, differences, trial changes and sign-off. No pay runs or staff assignments were made.

Additional files under `pb_client_setup/` are `models/__init__.py`, `models/pay_draft.py`, `models/pay_scheme.py`, `security/access.xml` and `tests/pay_scheme_cases.py`. Both sections share the review, translation and database test files above and this report.

### Checks for both sections

From `pb_client_setup/tests`

```text
python3 -m unittest pay_reader_cases
Ran 109 tests in 10.145s
OK
python3 -m unittest pay_fit_cases
Ran 34 tests in 28.606s
OK
python3 -m unittest pay_scheme_cases
Ran 8 tests in 0.713s
OK
```

- Passed Python compilation, XML parsing, access expression syntax and model references, translation parsing and format checks, JavaScript syntax, offline template compilation, sample converter and display checks, and whitespace checks.
- No database or browser in this sandbox. Did not run the upgrade, 21 database and HTTP tests, neighbouring suites, asset build, browser workflow, keyboard, screen reader, responsive layout or rendered contrast checks. Version stays `19.0.21.0.0`. No commit, push or deployment.

## Send-back 6

This replaces the Task 2 storage design above. **Build draft** saves only private `pb.cs.pay.draft` data. Its `account` holds column order, codes, labels, kinds, sources, inputs, roles, formulas, shared values, brackets and evidence. Review, acceptance, rebuilding and making a second draft use that data. Removing a file clears every draft using it. Deleting the plan also removes the uploads, readings and their attachments.

- Removed the engine link, flag, constraint, converter override and eight access rules. Dropped `pb_scheme_map`. Kept `pb_hr_payroll_formula` for codes and conversion checks, and `pb_blueprint` for existing calendar, payday and setup actions.
- `_engine_scheme()` creates temporary records on the same database connection for conversion only. Tracking and mail are disabled. The savepoint rolls back on success or error, then clears cached records.
- Suggestions need ten different matching people in one month. A shared amount must agree across every available month, with no missing amounts. A literal or fixed cell alone gets the same check. The page counts people once across months. It hides individual gaps and totals with only one contributor.
- Final settlements require an active scheme. Client setup stays at `19.0.21.0.0`. Final settlements moves to `19.0.1.4.4`.

### Future sign-off

Only an administrator or Payroll Manager should press **Create pay scheme**. Recheck company, permissions, file revisions, matches, draft fingerprint, evidence and replay results. Prevent duplicate creation. Create one ordinary `hr.formula.config` in draft state in the plan’s company. Show it in the usual scheme screens. Activation must pass the usual checks there. No replay or sign-off built.

### Checks

From `pb_client_setup/tests`

```text
python3 -m unittest pay_reader_cases
Ran 111 tests in 10.274s
OK
python3 -m unittest pay_fit_cases
Ran 34 tests in 30.111s
OK
python3 -m unittest pay_scheme_cases
Ran 13 tests in 0.776s
OK
```

- Passed Python compilation, XML parsing, translation parsing and format checks, review JavaScript syntax and whitespace checks.
- No database or browser here. Did not run the upgrade, 26 reading and draft tests, settlement or neighbouring suites, asset build, browser walk, layout or accessibility checks. Database tests cover table counts after successful and failed checks, clone, branch, variant, cleanup, evidence, privacy and active schemes. The earlier 204 passes cover the previous snapshot only. Test from released stage 2. No migration of earlier experimental drafts was attempted.
- No commit, push or deployment.

### Files changed this round

- `pb_client_setup/` — `__manifest__.py`, `security/access.xml` (restored), `models/{pay_draft,pay_fit,pay_read,pay_reader,pay_scheme,pay_words,start_pack}.py`, `static/src/pay_review.xml`, `i18n/{id_ID,vi_VN}.po`, `tests/{pay_reader_cases,pay_scheme_cases,test_pay_read}.py`
- `pb_hr_fullandfinal/` — `__manifest__.py`, `models/full_and_final.py`, `wizards/full_and_final_wizard.py`, `tests/test_ready_to_check.py`, `i18n/{id_ID,vi_VN}.po`
- `docs/handovers/clientsetup/SELFSERVE_S3_REPORT.md`

## Send-back 7

The reader records the exact rows that use the main formula. A rule must cover more than half of the full checked sheet, plus at least ten matched people and a majority of the matches. A personal top-up or a different fixed cell for each person stays out. Shared values from another sheet use the cell address internally. The normal view shows a neutral label. Read older files again if they lack row evidence.

- Build uses the stored reading and one 60-second deadline. A timeout discards that build. Countries without formula checks can still review the columns and change roles.
- **Check what we read** shows rules using file headings, evidence, rounding, rates and bands. Technical details fold away. Totals are counted once. The page identifies missing deductions totals.
- I chose a draft switcher so the reviewer can return to an edited draft. Reading again, clearing choices, changing month and removing a file explain what will be lost. Removal confirms what went. The person picker keeps the source row visible.
- Checked dates use the same local time. File buttons show status. Notes stay visible after confirmation. The file error and monthly settlement message explain what to fix. Updated English, Vietnamese and Indonesian.
- Added checks for temporary record cleanup, callbacks, interruption, generator close, existing values and settlement history. The database checks below are still pending.

## Task 3

**Check against your files** is on the same page. Administrators and Payroll Managers can check the current company before it goes live. No new route. The existing `pay_review` service handles replay, opening a cause, trying or using a fix and recording an exception.

- `pb.cs.pay.replay` holds one run per plan. It records the draft fingerprint, reviewer, months, progress, errors and checklist. `pb.cs.pay.replay.line` keeps one employee’s numbers each month. `pb.cs.pay.replay.cause` groups differences. None has access grants. Removing the source draft or plan removes its results.
- Each call checks up to 40 person-months. Normal batches stop taking more people after six seconds of calculation. A separate call groups each affected column. Interrupted checks continue. A changed draft starts a fresh check.
- Temporary engine records roll back before results are saved. Failed rules block dependent comparisons. Later differences fold into their cause. Only opening a cause shows individual amounts. A one-person total or typical difference is hidden.
- **Try this fix** only previews the change. **Use this fix** updates private draft data and runs another check. An exception needs a reason. The checklist counts each employee once across months. A missing file gross or net leaves the check open. If deductions have no total column, compare their sum or the gap between file gross and net.
- No sign-off, engine transition, pay run, payslip or client replay page. Version stays `19.0.21.0.0`.

### Checks for both sections

From `pb_client_setup/tests`

```text
python3 -m unittest pay_reader_cases
Ran 111 tests in 8.896s
OK
python3 -m unittest pay_fit_cases
Ran 34 tests in 27.313s
OK
python3 -m unittest pay_scheme_cases
Ran 15 tests in 1.204s
OK
python3 -m unittest pay_replay_cases
Ran 8 tests in 0.241s
OK
```

- 168 plain tests passed. Also exercised the product’s converter and calculation functions offline with invented rows and stand-in records. Clean and rounded trial results matched all 12 people. The hand entry left one difference. Division by zero produced a failed rule.
- Passed Python compilation, XML and translation parsing, translation format checks, JavaScript syntax, stylesheet compilation and whitespace checks. The offline component test used the repository’s Owl runtime, simulated service replies and jsdom. Its missing XML name checker used the local xmlchars library.
- No database or browser here. Did not run the upgrade, the 37 reading and replay database and HTTP tests, neighbouring suites, settlement tests, real rollback and access checks, asset bundles or browser walk. Batch timing, keyboard use, responsive layout and contrast remain unverified on a running site. The earlier 216 passes cover the previous snapshot.
- No commit, push or deployment.

## Send-back 8

The check now counts each person in each month. Each formula and total is checked again using the file’s inputs. A second error needs its own reason. A note settles the person for that month only after every difference is covered. The month and overall counts update together. A reviewer can leave out a month with a reason and put it back. One month with people must stay.

- Nearest rounding can go either way. Hand entries and other formulas have separate causes. The page shows a range only for several people. Hand entries can share a note.
- A new check carries notes by person, month, file values and column. It counts notes no longer needed and asks before losing notes it cannot carry. Older checks without proof of the same numbers require confirmation.
- Replay uses each month’s fixed values, the product’s refund rule, contract dates, and checks suited to money, rates, hours and whole numbers. Older drafts missing changed rates need rebuilding.
- Replay and trial share a six-second budget per request, including the temporary build. Only finished rows advance progress. Replay locks the draft. The page continues automatically and offers **Check again**.
- Kept the stylesheet repair at line 1142 and added a regression test. Updated file tabs, narrow layouts, progress, row choices, removal warnings, rule wording and number formats.
- The approved settlement already requests a report. A fresh company can get the first-print layout screen. The test supplies a layout if missing and checks the report name and rendered HTML. The settlement action is unchanged.

## Task 4

**Check what we read** opens **Pay from your files**. The five steps share one page. Administrators and Payroll Managers in the selected company can sign off before the site goes live.

- **Sign off this pay scheme** rechecks the sources, staff matches and checklist under lock. Only sign-off keeps the new scheme, rules and rate tables. It uses the newest rates and leaves the scheme in draft. Replay still rolls back. No person, contract, assignment, payslip or pay run is written.
- The plan keeps the scheme link, reviewer, time, months, counts and exception notes. A changed draft needs another check and explicit sign-off. Earlier schemes survive replacement and file or plan removal. Payroll imports use active choices. Formula imports default only to active schemes and still allow an explicit selection.
- The single allow-list addition is `/client-setup/pay` in `models/access.py`. Contacts see counts and questions. Only the main contact and Payroll topic owner can request names and figures. Private `pb.cs.pay.ask` records the choice, contact and time. Answers update draft choices or show beside the cause. A contact cannot approve an exception.
- PY-06, PY-07, PY-08, PY-13 and NS-12 use checked headings and shared rules. Deduction order follows file columns. AT-06 needs clear fixed days and exactly one eligible scheme because its editor requires a scheme. File answers remain unchecked. Edits, confirmations and **Start empty instead** are respected.

### Checks for both sections

From `pb_client_setup/tests`

```text
python3 -m unittest pay_reader_cases
Ran 111 tests in 11.023s
OK
python3 -m unittest pay_fit_cases
Ran 34 tests in 32.887s
OK
python3 -m unittest pay_scheme_cases
Ran 15 tests in 1.256s
OK
python3 -m unittest pay_replay_cases
Ran 14 tests in 0.522s
OK
```

- 174 plain tests passed. Compiled 144 Python files, parsed 21 XML files and both translation catalogs, and checked translation formats, JavaScript syntax and whitespace. Stand-alone Sass compilation passed.
- The offline component check passed with the repository’s Owl runtime, simulated responses and jsdom. Its missing XML name checker used the local xmlchars library.
- No database or browser was available. Did not run the upgrade, the 53 pay database and HTTP tests, neighbouring suites, settlement tests, real rollback, timing, sign-off, access or translation loading checks. Did not build the full application bundle or run Chrome functional, visual, keyboard, width or contrast checks.
- Version unchanged at `19.0.21.0.0`. No commit, push or deployment.

### Files changed this round

- `pb_client_setup/__manifest__.py`
- `pb_client_setup/controllers/{answers,start_pack,welcome}.py`
- `pb_client_setup/models/{__init__,access,pay_client,pay_compare,pay_draft,pay_fit,pay_read,pay_reader,pay_replay,pay_scheme,pay_sign,plan,start_pack}.py`
- `pb_client_setup/static/src/{client_pay.js,pay_review.js,pay_review.xml,setup.scss,start_pay.js}`
- `pb_client_setup/views/{start_pack,welcome}.xml`
- `pb_client_setup/i18n/{id_ID,vi_VN}.po`
- `pb_client_setup/tests/{pay_replay_cases.py,pay_screen_cases.cjs,test_pay_read.py}`
- `pb_hr_fullandfinal/tests/test_ready_to_check.py`
- `docs/handovers/clientsetup/SELFSERVE_S3_REPORT.md`

## Send-back 9

### What changed

- Imports keep every choice and put active company schemes first. Pay roles and headings take priority over cell styles. Comparisons allow for currency rounding and small calculation errors.
- Analyst mode blocks contact answers and former topic owners’ access to pay details. Shared amounts need evidence from their own column. Fixed rates can equal a salary.
- Each month uses its own formulas, rates and bands. Rounding can start later. Sign-off names and uses the latest included month. Replay and payslip totals count the same components once. The link checks the viewer’s access.
- Building gets 60 seconds. Each piece then finishes at least one person. Contacts see settled counts, closed questions, saved answers and sign-off. Removing a file keeps the remaining months visible and flags the change.
- Reviewers see answer changes and can edit or remove dated notes. Changed differences need fresh review. Updated wording, translations, step tracking and loading on demand.
- C1 was a test error. NS-12 retired into PY-13. C2’s final assertion followed a fresh copy, which needs the original rounding fix again.
- C3 brought over only the route-card switch, password checker mock and contact-link flush. No branch merge.
- A timed fitter case retried once on several runs. Skipping impossible sums and redundant rounding kept the original limits and assertions.

Final local results

- Reader — Ran 111 tests in 17.336s — OK
- Fitter — Ran 34 tests in 86.743s — OK
- Scheme — Ran 16 tests in 3.561s — OK
- Replay — Ran 16 tests in 1.614s — OK
- Pay review component checks passed. Offline Owl and jsdom used simulated replies and xmlchars for the missing XML name checker.
- Python compilation, XML, both translation files, JavaScript syntax, standalone stylesheet compilation and whitespace checks passed.

### What I could not run

No database tests, upgrade, server asset build, browser walk or sign-in timing. No commit, push or deployment.

### What still needs checking

Verify simultaneous sign-off, scheme editing and version history, payslip totals, permissions and screen layout on the server. Three C3 failures need product changes outside scope and remain untouched.

- `test_forced_password_page_reachable_for_client` needs the first-password routing fix.
- `test_agency_invite_cannot_send_contact_link` needs the agency email guard.
- `test_manager_cannot_strip_or_restore_group_or_switch_account_type` needs group access caches cleared after rollback.

## Send-back 10

### What changed

- Older months saved as values use the newest rule or the rule the reviewer accepted. Each matching column gets one short message. A different amount can have a note. An unsupported formula still needs review.
- Signing again checks the latest included month, the rules to save and the rules already stored. If these still agree and the scheme is still a draft, the same scheme keeps its ID. The plan records the new files, reviewer, date and checklist and keeps the earlier sign-off. A changed rate creates a new draft. Neither advanced import screen has a default override.
- Money roles and totals take priority over headings and cell styles. Reviewers can still choose Hours or A rate. The tighter currency check allows at most half the rounding unit, capped at one.
- Removing a needed note or changing the included months makes sign-off out of date. A note follows the original difference, including its direction. A change of a rounding unit or more needs a fresh review. A rounding fix can end in an older month.
- Previous checks need to run again. Older drafts that did not distinguish pasted values from unavailable formulas need rebuilding. The contact sees a waiting message until a check finishes. Saved notes count distinct people. Updated English, Vietnamese and Indonesian counts.
- Added database cases including both pasted-value routes, a single difference, replacement files, withdrawn evidence and shared amounts. Nine matches or one exception cannot show a shared amount. Ten unanimous matches can.

### Local checks

The timed fitter case in the last report was `ReviewCases.test_third_batch_and_full_confirmation`, including the mostly-zero 5,000-row sample. Plain tests now count budget checks. The timeout test runs out on purpose. Product time limits are unchanged.

- Reader — Ran 111 tests in 40.573s — OK
- Fitter — Ran 34 tests in 131.648s — OK
- Scheme — Ran 17 tests in 4.803s — OK
- Replay — Ran 19 tests in 2.594s — OK
- Pay review component checks passed. The offline Node run used simulated replies and jsdom with xmlchars for the missing XML name checker.
- Python compilation, JavaScript syntax, XML, both translation files and whitespace checks passed.

No database tests, upgrade, server asset build or browser walk ran. No commit, push or deployment.

## Send-back 11

### What changed

- MF1. A completed build stores draft format 1. Older drafts need one rebuild. After that the format number and file revisions determine whether to rebuild. A typed input in the newest month uses each month's own value, even if older cells contain formulas.
- MF2. Sums of days, hours, rates and counts keep their units. A half-day difference now needs review. Money totals and explicit pay roles stay in place.
- SF1–SF4. A fix follows the newest rule into pasted months that use it. A blank or dash in a pasted result counts as zero. The three totals still need evidence. A strict majority of typed cells makes a mixed column a typed input for that month. Pasted differences can share a note for one column in one month only if every gap is at most two currency units. The server enforces that limit.
- SF5–SF7. A small allowance covers half-cent ties. The limit remains one currency unit. Rate headings without a percent sign require values from zero through one. Updated how the listed English, Vietnamese and Indonesian headings are read.
- SF8–SF9. A money note cannot cross zero or move by a whole currency unit. Smaller rounding units still apply. A resolved difference no longer asks for another review.

Kept the checker's six-decimal rounding and repeated sign-off test. No screen text changed. The existing Vietnamese and Indonesian translations cover the reused controls.

### Local checks

Each listed fault has a plain regression test. The new cases failed before the fixes.

- Reader — Ran 111 tests in 23.064s — OK
- Fitter — Ran 34 tests in 88.934s — OK
- Scheme — Ran 21 tests in 4.014s — OK
- Replay — Ran 26 tests in 2.988s — OK
- Pay review component checks passed in Node with simulated replies.
- Python compilation, review XML, translation checks and whitespace checks passed.

Added database tests for draft rebuilding and the shared-note limit. Database tests, upgrade and browser walk were not run. No commit, push or deployment.

## Checker's fixes after send-back 11 (2 January 2027)

Review 8 found one must-fix fault and seven smaller ones; the checker fixed them directly:
- A half-formula column in the NEWEST month keeps its question ("We could not work out the
  rule"); only the reviewer may turn it into a typed column.
- Headings that count time ("Overtime hours (150%)", "Ngày công") are read as time; headings
  with a money word ("Tiền làm thêm giờ") as money; a percentage cell format is honoured.
- A fix for one old month leaves pasted months alone. Blank pasted cells allow 1e-6.

Walk 5 (administrator and contact, a pasted October, a leave-days total with one wrong row):
the whole journey works and every count was right. Fixed after it:
- A contact's answer that changes nothing no longer undoes the finished check.
- Nobody is asked whether days, hours or rates add to pay.
- Who chose a pay role no longer counts as a rule change, and a real new draft scheme is announced.
- Empty question and difference sections are hidden after sign-off.

Left as is: an exception that is removed and put back restores the earlier sign-off.
