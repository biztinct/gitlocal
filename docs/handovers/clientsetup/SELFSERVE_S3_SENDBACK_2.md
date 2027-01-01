# SELFSERVE S3 — send-back 2 (reader and number matching: second stress test, and a change of approach)

The fixes of send-back 1 hold on the exact cases listed, and the real workbooks now read (24 of
40; most of the rest are truly not pay tables). But a second stress test with nearby, plausible
layouts still found silent wrong readings. Guessing rules alone will never cover every workbook,
so this round does two things: it fixes the faults found (Part 2), and it makes the reader
**honest and correctable** (Part 1), so that what a rule gets wrong is seen and put right by a
person before anything is built on it. Report under "Send-back 2".

## Part 1 — honest and correctable (new, the orchestrator's call)

P1. **Corrections.** `read_pay_file(data, filename, sheet=None, *, corrections=None, seconds=…)`.
`corrections` is a plain dictionary a screen will fill when a person fixes the reading:
`heading_rows` (list of row numbers), `key_column`, `name_column`, `columns` (per column letter:
`use` = `pay` / `detail` / `private` / `leave_out`, and optionally `label`), `rows` (per row
number: `person` true or false), `totals` (gross / deductions / net / employer_cost → column
letter or null). A correction always wins over a guess and is echoed back in the reading
(`corrected: true` on what it changed). Unknown or impossible corrections come back as a problem,
never an exception.

P2. **Show your work.** The reading gets a `review` block, meant for a "Check what we read"
screen: the heading rows used; the key and name columns; for every column the label, the kind
and, when it was dropped or reclassified by a rule, why (`private by its heading`, `side table`,
`person detail`…); every row between the headings and the end of the sheet that was NOT taken as
a person, with its row number and the reason (`total`, `group line`, `column numbers`, `blank`,
`signature`, `after the table`); and the first and last three people as read (row number, key,
name). Nothing is left out or changed without a line here.

P3. **Self-checks that turn a silent fault into a warning.**
- Cross-foot: when the sheet has its own grand-total row, the people read must add up to it in
  every number column (within 1). Where they do not: "Your total for 'Basic pay' is 812,400,000.
  The people we read add up to 798,150,000. Check the rows we left out." (in `warnings`, with the
  column and both numbers in a structured field).
- Headcount: a running-number column (1, 2, 3…) whose last number differs from the people count,
  or a "Headcount" / "Tổng số" cell that differs → a warning with both numbers.
- Names: when the key or name of most people looks like a number or a pay word → a warning ("The
  names we read look like amounts. Choose the name column.").
- Totals: Gross − Deductions ≠ Net for most people with the columns chosen → a warning and no
  totals, not a wrong total.
- Every private column and every column left out is named in a warning once ("We hid the values
  in 'Bank acct'." / "We left out 'Department cost' because it is beside the table.").

P4. The rule for every doubtful case stays: keep the data, say the doubt. A reading with
warnings is still `read`; the screen will ask the person to look before going on.

## Part 2 — faults found (each with an invented sample and a test)

### Must fix

M1. **A pay column becomes the person's name, or is lost** (R103–145).
`Staff number | Basic | CPF (Employee) | CPF (Employer)` gives every person the name "1000",
"1200"… with no warning and the CPF amounts gone. With a real Name column, `CPF / BHXH / SI /
Pension / Insurance (Employee)` and `CPF⏎Employee` become "related" and their values are dropped.
A bracket, slash or line-break part may set an identity only when the other part is also an
identity word or neutral; a column whose cells are amounts is never a name.
M2. **Pay columns deleted as private, no warning** (R83–88, R122): `Net pay (to bank account)`,
`Số tiền chuyển tài khoản`, `Transfer ke rekening`, `PAYE (IRD)`, `National insurance`,
`Passport allowance`, `ID card fee`, `Tax no. of dependants`. When the label also has a pay word
(pay, salary, fee, allowance, deduction, PAYE, insurance, chuyển, lương, phí, tunjangan,
potongan…) or the cells are amounts used in arithmetic, keep the column, with a warning.
M3. **Private numbers kept as `typed`, no warning** (R83–88, R507–509), as number or 9-digit
text: `Số BHXH`, `Mã số BHXH`, `Số thẻ BHYT`, `Số CMT/CMTND`, `Số định danh`, `TK ngân hàng`,
`No BPJS`, `Nomor BPJS`, `KPJ`, `No KK`, `Bank acct`, `FIN`, `Tax identification number`,
`Social insurance number`; and `Number` / `Số` under a merged `Bank details` /
`Thông tin ngân hàng` group. Add the words; treat bank and identity groups by word; apply the
safety net to whole numbers of 9 or more digits that no formula uses and that do not add into
any total, with a warning.
M4. **Real people removed by their own formula** (R91, R561): a year-to-date column
`=SUM(C$2:C3)` leaves 1 of 5 people; `=SUM(C$2:C$6)` on every row gives "no people yet". A row is
a summary only when its SUM runs over its OWN column, and never when it has both a staff number
and a name unless the sums agree.
M5. **An unpaid person disappears** (R587): in a names-only or staff-number-only sheet someone
with blank pay is taken as a group line; when they are last, or just above Total, there is no
warning. Keep them (with a warning) unless people follow and the row looks like a group.
M6. **Non-people counted, no warning** (R534–610): column-number rows `(1) (2) (3)…`,
`A | B | 1 | 2 | 3=1+2`, `1,2,3,5,6` (the first becomes a person with pay −3, −4, −5);
department subtotals ABOVE their people as plain values (`Khối văn phòng | 300`) or as `=C2+C3`;
`Average` and `Maximum` rows, including `=AVERAGE(...)`. Recognise numbering tokens; compare each
row with the rows below as well as above; any formula pointing at other rows of its own column
is a summary.
M7. **A side table is attached to people** (R459): `…Net pay | (blank) | Department | Cost` gives
person 1 "Shop" and 500; `Gross pay | Amount` beside the table even becomes the gross total.
After a blank column, leave out columns unless they are filled for most people, and say so.
M8. **A pivot sheet is read as people** (R837): `Employee | An | Binh | Chi` with pay items down
the side gives people named Basic, Meal and Tax. Stop when most row keys are pay words: "The
people are across the top of this sheet. We need one row for each person."
M9. **Common groups and titles stop or spoil the reading** (R80, R136, R418–430): merged
`Staff details`, `Thông tin cá nhân`, `Thông tin chung`, `Nhân viên`, or a title over Staff
number and Name, gives "headings but no people yet"; so do merged `Company: | Orchid` lines right
above the headings; a title merged over the pay columns only loses Gross, Deductions and Net
silently. Cancel a role only for known changing groups (bank, manager, insurance, allowance…).
M10. **The commonest rule comes out wrong** (F53–61, F363–375): `ROUND(Basic × 8%)` in whole
money gives "7.9999998392% of B" with no rounding; across 8, 1.5, 1, 10.5, 17.5%, 141 of 200 runs
with uneven salaries were wrong (round-thousand salaries were always right); with 4% bad rows
cents data gives 10.500042%. Compare the rounded forms for whole numbers too, score only the
matched rows, and prefer the shortest rate (fewest digits) that matches as many rows.
M11. **One-off coincidences become rules** (F227): one person with 3 leave days and a 1,500,000
payout gives "50,000,000% of L, matches 100 of 100"; with unrelated one-off columns 11 of 40 runs
gave a false rule. Require at least five matched non-zero rows with different amounts; count
distinct value patterns, not people (two pay grades gave a false rule in 18 of 40 runs).

### Should fix

- Any number or date in the heading row (days 1–31, `2026`, a month date) gives "could not find
  a pay table" (R404). Two months side by side under date headings: the month is lost and the
  headings repeat with no warning.
- A fixed cell holding a date or text (`$B$1` = period start) blocks the file with "needs a
  number" (R656): keep it as a fixed text/date value with a warning.
- `ID` as the only staff column is dropped and the name becomes the key; small ids then mask
  literals (`=C2*1+8` becomes `=C2*"[private]"+"[private]"`): mask only long literals.
- `Full name (as in passport)` is made private. A merged department cell reaches only its first
  person. Number format `"NV"0000` gives key `11`, not `NV0011` (use the displayed text for keys).
- A bank payment file that has a `Name` column is read as pay. A hidden sheet with more people
  wins without a word.
- Fitter: "Same as B, 96 of 100" is returned although B + a rare bonus matches all 100 (prefer the
  rule that explains more rows); 35,000 per day reads as "3,500,000% of D" (say "35,000 for each
  1 of D" when the rate is far above 100%); batches are first come, first served so later columns
  go unsearched (share the time budget fairly); when two source columns are identical, say so.

### From the real workbooks (second look)

- "Some columns have no heading" stopped four real pay sheets. It is a warning: give the column a
  label such as "Column AG (no heading)" and keep it.
- "Cell I7 holds an error" stopped two real files (a few `#N/A` / `#DIV/0!` cells). It is a
  warning with the cells listed (at most ten, then a count); those values are missing, not zero.
  Stop only when most of a column is errors.
- A workbook with eight sheets was refused because one sheet could not be opened. Skip that
  sheet, read the others, say which was skipped.

## What must keep passing

Everything the second test marked PASS (running number first; same name twice; leading zeros;
the same person on two rows; two months under text groups; protected / filtered / hidden rows;
ALL CAPS, colons, `(*)`, `BHXH 8%`; formula headings; percent columns; negative deductions; VND
and USD with a rate cell; previous-row running total; `IFERROR(VLOOKUP())` to another sheet;
5,000 people, 300 columns, 21 sheets; renamed .xls / HTML / encrypted files; fitter: no false
rule for minimums, brackets, pay by days, two bases; `ROUND(x,-3)`; caps).
