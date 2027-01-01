# SELFSERVE S3 — send-back 3 (reader and number matching: third stress test)

The third test built about 640 invented files. Formula shapes, `corrections` handling and
robustness are close to ready; no exception escaped. What is left is a short list of SILENT
faults, a self-check that shouts too much, and speed. After this round the database and screen
parts are built on the reader, with two more safety nets behind it (every pay row must match a
person in Payobook; the replay compares every number with the file), so the aim here is narrow:
**no silent fault in 1–6, calm self-checks, and the speed limits.** Rebuild script for the
failing samples: `/private/tmp/claude-502/s/508092426604/scratchpad/stress3/rebuild.py`
(optional folder argument saves the .xlsx files). Report under "Send-back 3". R = `pay_reader.py`,
F = `pay_fit.py`; line numbers are of the delivery after send-back 2.

## Must fix

1. **Total and group rows become people, silently** (headings `Staff no | Name | Basic | Bonus`):
   a value row `(blank) | Marketing | 2100 | 30` above its two people (6 people instead of 4, pay
   doubled); `OPS | (blank) | 2100 | 30`; `Total staff cost` one cent off, or `Totals` while a
   person is missing; `Adjustment | -50`; a numbering row `(a) | (b) | (1) | (2)`; labels
   `Total (6 pax)`, `TOTAL SGD`, `Tổng cộng (VND)`, `Total Payroll`, `Sum`, `รวม`,
   `Subtotal Operations`, `Operations total`, a bare department name; `Number of employees: 7`,
   `Headcount: 7`, `Tổng số nhân viên` in one cell. Causes: `_TOTAL` needs a full match (R144);
   sums must agree within 0.005 (R956); `_above_group` and the group words are fixed lists (R901,
   R1003); `_numbering` accepts only `A, B` then plain numbers (R854–863).
   **Rule to build:** a row that does not have BOTH a staff number and a name is compared with
   the rows above and below, whatever its label, with a money tolerance (1 in whole money, 0.01
   otherwise, or 0.001% of the amount): if most of its number cells equal the sum of a run of
   neighbouring people, it is a summary. A row left in doubt is kept AND named in a warning with
   its row number ("Row 14 'Marketing' may be a total, not a person. Check it."). A total label
   is matched as a word at the start, not the whole cell.
2. **Real people dropped because of their name**: `Nguyễn Hoàng Phong`, `Phạm Minh Khôi` match
   "phòng" / "khối" once accents are removed (R901, R1004). Never strip accents for the group
   words; a row with a running number or staff number and a name of two or more words is a
   person.
3. **A money column stored as text loses every value, silently**: `S$ 1,200`, `SGD 1,200.00`,
   `RM 950.00`, `1.200.000đ`, `2.000.000 VNĐ`, `500-`, `−500` (long minus), `1,20,000` (Indian
   grouping). Read them as numbers (`_clean` R227–230, grouping check R254). `7:30` stays text.
   When a column under a pay-like heading is text and most cells hold digits, say so in a
   warning and let `use: "pay"` with an optional `number_format` correction recover it.
   Decimal marks: add a correction `decimal_mark` (`.` or `,`) for the file or a column, so
   `950.000` can be told to mean 950,000.
4. **Private values returned**: as `typed` numbers of 8 digits or fewer — `Acct`, `EPF No`,
   `KWSP No`, `SOCSO No`, `KiwiSaver no`, `Phone`, `Mobile` (also `0912 345 670`), `Year of
   birth`; `Number` under a merged `Payment details`, `Banking information`, `Chuyển khoản`,
   `Rekening`, `CCCD`, `Insurance`, `BHXH`, `Tax`; an e-mail or account number written inside a
   formula (`=IF(G2="ann0@orchid.test",1,0)`) or held in a fixed cell. Add the words and groups;
   text with a leading zero and 6 or more digits is an identifier; mask e-mail addresses and long
   digit runs inside formula text and fixed cells. E-mail, address, date of birth and phone
   columns must come back as `private` (not `text` / "pay column") with the warning that names
   them. A correction that un-hides a private column (`use: "pay"` / `"detail"`, `key_column`,
   `totals`) is allowed only with an explicit `show_private: true` on that column, is echoed as
   a warning, and is documented; without it the correction comes back as a problem.
5. **Values on other sheets are missing, silently**: `=C2*Params!$B$1`, a named cell on another
   sheet, an external workbook — `fixed` is empty and nothing says so (R1062–1063). Read the
   value from the other sheet (same masking rules) into `fixed` with its sheet name; an external
   workbook or an unreadable reference gives a warning naming the cell. When some rows use a
   different literal in the same formula (0.15 instead of 0.1), put it in `review` and in a
   warning, not only in `different_rows`.
6. **Totals dropped and not correctable**: a units row (`VND | VND…`) under the headings loses
   gross, deductions and net (`_role` reads only the last heading part, R179); one unpaid
   person in six, or a net pay that includes a reimbursement, clears all totals (R1223–1242),
   and `totals` chosen by hand still returns `{}`. A `totals` correction always wins (with a
   warning when the arithmetic does not agree, giving the count of people that differ). Without
   a correction: ignore people with blank pay in the arithmetic test, keep the totals found by
   their headings and warn. Recognise `Net wages`, `Net Payable`, `PAYE & Deductions`,
   `LƯƠNG THỰC LĨNH`, `Còn lại`; when gross is found and net is not, say "We could not find the
   net pay column. Choose it."
7. **A pay column becomes a person detail**: `Chức vụ`, `Position`, `Job` holding amounts
   (position allowance) → its amounts vanish (only name columns are checked, R755). Any detail
   column whose cells are amounts is a pay column, with a warning.
8. **The wrong sheet wins**: Payroll (6 × 7) loses to Attendance (6 × 31) and to a longer staff
   list (R1453). Prefer the sheet with gross / net / pay headings and formulas; when two sheets
   are close, say which was read and which was not.
9. **Names lost**: `Họ | Tên`, `Given name | Family name`, `Surname`, `Name of the employee`
   → no name, no warning. Join split names; when no name column is found, warn. Also recognise
   `Mã | Tên NV`, `EE ID | EE Name`, `Emp Name`, `Name of Employee`, `Worker ID`,
   `Full Name (English)`.
10. **Size**: one stray cell at B1048000 gives 1,047,992 blank rows and 37.7 MB (R1281). Blank
    gaps are ranges; the table ends after a long blank run, with a warning naming the stray
    cell. The whole result for 5,000 × 80 must stay under 20 MB.

## Self-checks: fewer, truer warnings

- **Cross-foot** picks the LAST "Total" as the grand total (R1316–1318): department totals with
  no grand total, a second table's total, or a company cost line then give one warning per
  column (74 on one sheet; real workbooks show the same). Compare first against the sum of the
  department totals; choose the total row whose numbers best match the people read; skip columns
  that should not be summed (averages, standard days, daily or exchange rates, text); tolerance
  as in item 1 and the number of people × 0.5 for rounded totals.
- **One warning, not one per column**: "Your totals do not match the people we read in 12
  columns. The biggest gap is in 'Basic pay': 812,400,000 against 798,150,000." Details stay in
  `review.cross_foot`. Amounts are rounded for display (no `31,165.199999999997`).
- The advice must fit the fault: when the people add up to MORE than the total, say "Check for
  total rows we read as people (rows …)", not "rows we left out".
- "The keys we read look like amounts" must not fire for ordinary numeric staff numbers
  (R1295); running numbers that restart for each department are not a headcount fault.
- Should fire and does not: 4 of 100 people with net pay off by 5,000 (say how many people
  differ); differences under 1 in small-number columns.
- General rule for warnings: at most one line per kind, with a count and the worst case; the
  full list in `review`.

## Speed

- A correction makes the table be read twice (R1443 and R1465): 5,000 × 80 with any correction
  takes 45 s and hits the limit. One read; with corrections no slower than without.
- 5,000 × 80 with 38 formula columns: 27.5 s here. Target 15 s.
- A named sheet must not read the other sheets (12 sheets × 800: 5.3 s either way).
- Fitter: 60 columns × 5,000 leaves 54–59 columns unsearched at 30 s and at 120 s. Search on a
  sample first (at most 400 people, spread across the file), confirm the winner on everyone,
  and share the time fairly so every column gets a first pass. Target: all 60 columns given a
  verdict in 30 s.

## Fitter

- 35,000 × days for 400 people with days 18–23 finds nothing because ten distinct values are
  required (F231): for a per-unit rate, six distinct inputs are enough when at least 30 people
  match exactly.
- "5% above 11,000,000, rounded" reports thresholds such as 11,000,002 or 10,999,997.5 as a
  full match: snap a threshold to the roundest number in the range that still matches everyone.
- A bracket table with 3% of people in the top bracket gives the lower rule at 97%: keep it but
  say "does not fit 12 people, all above 50,000,000" (the unmatched people share a pattern).

## Smaller, same round if cheap

A rate table touching the pay table is read as pay columns; a group heading centred without
merging labels CPF as `Earnings / CPF`; headings repeated for each department need each repeat
marked by hand (treat an exact repeat of the heading row as a heading, and go on).

## What must keep passing

Everything in send-backs 1 and 2, and what the third test marked PASS (formulas: absolute and
mixed cells, names and ranges, VLOOKUP, SUMIF, INDEX/MATCH, previous-row, typed-over and error
cells; 452 impossible corrections raise nothing; row, column and label choices always win;
CSV forms; merged headings; hidden rows and columns; 1 or 2 people; limits; fitter: 11 rates,
caps, no false rule for brackets and pro-rata pay at 10–20 people).
