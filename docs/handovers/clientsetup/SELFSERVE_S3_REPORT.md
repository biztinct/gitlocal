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
