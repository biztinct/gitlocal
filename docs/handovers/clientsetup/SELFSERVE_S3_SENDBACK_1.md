# SELFSERVE S3 — send-back 1 (the stand-alone reader and number matching)

## Part A — what real pay workbooks did to the reader

The orchestrator ran `read_pay_file` on 40 real workbooks kept on the owner's computer (private:
only layout facts were looked at — never names or amounts — and no real file may be copied into
the repository, a test or a report). 36 tests pass on the invented samples, but on real files the
reader read 13 of 40. About 15 of the 40 are truly not pay tables (one-person pay summaries, cost
calculators, bank payment files, project sheets) and are rightly refused. The rest are real pay
tables it should read. For each layout below: make an INVENTED sample in `make_pay_samples.py`
that has the same shape, a test, and the fix.

A1. **Bilingual headings with a line break** — the most common real shape and the reader finds
no table. Headings look like `Mã nhân viên⏎(Code)`, `Họ và tên (Full name)`, `Vị trí⏎(Position)`,
`Loại (Type)`, `Ngày bắt đầu⏎(Commencement date)`, `Lương hợp đồng (Gross salary)`,
`Lương bảo hiểm (Insurance salary)`, `Ngày công chuẩn⏎(Standard days)`. Normalise a heading
before matching: line breaks and repeated spaces become one space; text in brackets is a second
label (match either part); slashes too (`Type⏎/ Loại thanh toán`). Widen the identity synonyms:
staff number = `Mã nhân viên`, `Mã NV`, `MSNV`, `Mã số`, `Employee ID`, `Emp ID`, `Emp. Code`,
`Staff ID`, `Staff No`, `Code`, `NIK`, `NIP`, `No. Karyawan`; name = `Họ và tên`, `Họ tên`,
`Full name`, `Employee name`, `Name`, `Nama`, `Nama karyawan`, `Nama lengkap`. A first column
headed `No.` / `STT` / `TT` with 1, 2, 3… is a running number, never the person key.

A2. **A table of values only** (an export: 100 people, 80 columns, no formula at all) was
refused. It is a valid pay file: every column is `typed`; number matching (task 2) does the rest.

A3. **The heading row is not near the top** and the sheet has many merged cells (a title block of
five to thirty rows, then the headings at row 6, 12 or 29). Search at least the first 60 rows.

A4. **"More than one table on this sheet" stopped a real pay sheet** (68 people, two heading
rows at rows 9–10, a small legend or summary table beside or under the main table). Choose the
largest table, read it, and return the other table as a note, not as a problem that stops the
reading. Stop only when two tables of similar size both look like people tables.

A5. **"Use no more than 300 columns" on workbooks whose used range is inflated by formatting.**
Count filled columns, not the sheet's declared width; ignore empty trailing columns and rows.

A6. **"We could not open this pay file" on a workbook that plain `openpyxl.load_workbook`
opens** (8 sheets, first sheet headed `No. | Employee ID | Full name | DOB | Position | …`). When
the fast reading path fails, fall back to the plain loader before giving up.

A7. **Totals by name were missed** on Vietnamese and Indonesian sheets. Add, at least: gross =
`Tổng thu nhập`, `Tổng lương`, `Lương gross`, `Gross pay`, `Gross salary`, `Total earnings`,
`Total income`, `Gaji kotor`, `Total pendapatan`, `Penghasilan bruto`; deductions =
`Tổng khấu trừ`, `Các khoản khấu trừ`, `Total deductions`, `Total potongan`, `Jumlah potongan`;
net = `Thực lĩnh`, `Thực nhận`, `Lương thực nhận`, `Net pay`, `Net salary`, `Take home pay`,
`Gaji bersih`, `Take home`; employer cost = `Chi phí công ty`, `Tổng chi phí`, `Company cost`,
`Employer cost`, `Total cost`. Arithmetic detection stays the second way.

A8. **Functions seen in real files**: `IF`, `MAX`, `MIN`, `ROUND`, `SUM`, `AND`, `OR`, `FLOOR`,
`ABS`, `ISBLANK`, `COUNTIF`, `HLOOKUP`, and `IFS` (which openpyxl reports as `_xludf.IFS`).
Report `_xludf.`/`_xlfn.` functions under their plain name.

A9. **Better words when it is not a pay table.** Headings and formulas but no people: "This file
has headings but no people yet. Upload a month that was paid." A sheet that lists pay items down
the side for one person (`Item | Amount`, `Earnings | Monthly | Annual`): "This looks like the
pay of one person. We need a table with one row for each person." A bank payment file
(`Payee account`, `Payment amount`): "This looks like a bank payment file. We need the pay table
it was made from."

A10. **Several months as several sheets** (4 and 8 sheets in real files, one month each): the
candidates list must let a person read each sheet as its own month; say in the docstring how.

## Part B — independent review and stress test (about 50 invented layouts)

Result: NOT READY. Both files fail on ordinary payroll layouts, mostly with `state: read` and no
problem reported — the dangerous kind. `R` = `pay_reader.py`, `F` = `pay_fit.py` (line numbers as
delivered). Fix each, with an invented sample and a test that fails without the fix. **A reading
that is unsure must say so in `problems` (or a new `warnings` list that does not stop the
reading); silence is the fault.**

### Must fix — people lost or invented

B1. **Real people dropped as totals** (R72, R275). `_TOTAL` is tested on job and department and
matches the start of a phrase: jobs "Công nhân", "Tổng giám đốc", "Cộng tác viên", department
"Total Rewards", names "Cong Demo", "Demo Total" are dropped (1 of 4 people left). Test only the
staff and name cells, match whole phrases, and never drop a row that has both a staff number and
a name unless the sums confirm it is a total.
B2. **Non-people counted as people** (R287–307): a column-number row (1, 2, 3…) under the
headings; a group line "I | Khối văn phòng" with `=SUM(D4:D5)`; a subtotal under a one-person
department; the signature block ("Kế toán trưởng | Giám đốc" and the signers' names); lines such
as "Headcount", "Exchange rate", "Health rate" under the table. Skip number-sequence rows and
rows whose formulas sum other rows vertically; after a grand total or a blank row, stop, or
report what was left out.
B3. **A real person dropped by coincidence** (R295–301): staff-number-only sheet, A1 and A2 are
1000/50, A3 is 2000/100 — A3 vanishes. Require a label or a SUM formula as well; otherwise keep
the row and flag it.

### Must fix — wrong person or wrong column

B4. **The last part of a grouped heading overrides everything, and the last duplicate identity
column wins** (R89, R268): "Social insurance / Employee" becomes the name (keys become "80",
"160"); "Phụ cấp / Chức vụ" (position allowance) becomes the job and the pay column is lost;
"Bank / Name" makes the key the bank's name; "Manager / Staff no" makes the key the manager; in
side-by-side tables the left table's pay goes to the right table's people with no problem
reported; "Employee name" followed by "Employee #" loses the name. The first identity column
wins; use the last heading part alone only under a neutral group (Person, Details, Thông tin…);
a repeated staff heading means "more than one table".
B5. **Private patterns match inside words, so pay columns are deleted** (R67–71, R82, R85):
"Tunjangan komunikasi" and "Tunjangan teknik" match `nik`; "Lump sum stipend", "Room stipend"
match `mst`; "Paid normal hours" matches `idno`; "Paid by / Bank" amounts are dropped; a title
merged over part of the table ("CV Anggrek Teknik") makes the whole sheet unreadable. Match whole
words on each heading part. "NIK" as the only staff-number-like column is the person key (keep it
as the key; it is still never shown to contacts).
B6. **Private numbers returned in `values`** (R67–71): IRD number, TFN, NRIC, PAN, BSB, A/C,
Beneficiary a/c, BPJS No, Số sổ BHXH, UAN, Work permit no all come back as `typed`; private
literals survive in `formula` and `relative` (`=IF(B2="8765432101",1,0)`). Add these words; mask
string or long-number literals in formulas that equal a private value. A column of long digit
strings that is not money (10+ digits, no arithmetic on it anywhere) is treated as private even
without a known heading.

### Must fix — wrong amounts

B7. **Separators decided cell by cell** (R105–109): in a semicolon CSV "5.000.000" reads as
5,000,000 but "500.000" reads as **500**; "1,125" hours reads as 1,125. Decide per column (then
per file), and report ambiguity.
B8. **Number columns called `text`** (R389–392): a bonus filled for 4 of 10 people is `text`; so
is a column that is half formula, half typed. A column whose filled cells are numbers is `typed`
(record how many are filled); half formula / half typed is `mixed`.
B9. **Two heading rows without merged cells** (R232–243, R405): only the top row is used; "Tax"
is labelled "Deductions" and becomes the total deductions column; "Loan" has no heading. Join a
second text-only row when the key cells below are blank.
B10. **Totals are not checked** (R405): "Income tax / Deductions" (a relief) became total
deductions; with two Net columns the last wins. A total by name must also pass the arithmetic
(Net = Gross − Deductions in almost every row) when the three are present; when two candidates
remain, return both and a warning.

### Must fix — formulas

B11. **References with a sheet prefix stay absolute** (R322–323, R351): `=Att!B2`, `=Att!B3`…
give one shape per person and `relative` is fixed to the first person's row. Make the row part
relative after `!` (keep the sheet and the column).
B12. **Whole-column references collide with same-row ones** (R323, R352): `=B2/SUM(B:B)` becomes
`=B/SUM(B:B)`, exactly what `SUM(B2:B2)` gives. Use a distinct token for whole-column and
whole-row ranges.
B13. **Fixed cells outside the heading rows return `value: None` silently** (R328–333): a rate
row under the headings (`C$2`), a parameter below the table (`$B$7`). Read them from wherever they
are; no value → a problem.
B14. Also: array formulas return `formula` and `relative` as None (R375); `""` results and
`#N/A` trigger "Open this file in Excel, save it…", which can never clear them (R372: say which
cells hold an error instead); spacing (`B2 + C2` against `B2+C2`) counts as a different shape;
constant names (`SIRATE`=0.08) are left unresolved and unflagged; a same-sheet rate table keeps
only its two corner values; `=5000/26*20` differing per person is `formula` with the first
person's figure as the main shape (call it `typed`: the numbers differ, the shape is arithmetic
on literals).

### Must fix — number matching (`pay_fit.py`)

B15. **A rounder rate beats the true one** (F55–56, F286): pay of 200–390 with cents, a true
2.75% is suggested as "3% of B, matches everyone" in 20 of 20 runs; 8.25% became 8% in 19 of 20.
Among the rates that pass, take the one with the smallest total error, and scale the tolerance to
the numbers (B16).
B16. **±1 swallows small numbers** (F277–284): hours of 0–2 give "1 for everyone"; rates of
0.02/0.05 give "0.035 for everyone". The tolerance is the smaller of the money tolerance and a
small share of the column's own size and spread.
B17. **A sparse column is suggested as zero** (F280): 5 of 100 people got an advance → "0 for
everyone, matches 95 of 100". Require the matches among the non-zero rows.
B18. **No minimum evidence** (F244): one row gives a constant; two rows of unrelated numbers gave
a rule in 52 of 60 runs; for bracket tax a false "floor" appeared in 18 of 40 runs at 3 people,
8 of 40 at 5. Require at least 10 distinct rows (fewer → no suggestion, say why), and several
rows on each side of a cap or floor.
B19. **No time limit**: Basic matching 92% of rows plus 20 mostly-zero columns took 42 s at 5,000
rows, 134 s at 15,000; 60 identical columns at 93% took 172 s. A time budget per column and for
the whole search, with "not searched: out of time" in the result; drop duplicate columns first.
B20. Blanks are not zero (F172: Basic + OT − T not found when OT has blanks — treat a blank as
zero inside sums only); the first column within ±1 wins over an exact one; 1.002 × B is called
"Same as B".

### Should fix

- One bad sheet rejects the file (R465, R302, R128): a 5,100-row attendance log beside a good pay
  sheet, or a styled empty cell past column 300. Skip that sheet and say so.
- The reader on 5,000 × 180 stopped at the 20 s limit and returned nothing: return what was read
  with a problem, and make the limit an argument the caller sets (the page will allow more).
- Silent losses: duplicate staff numbers; amounts on rows with no key (two lines per person);
  `[h]:mm` hours read as text; "VND 5,000,000"; hidden person rows included without a word; four
  heading rows read as one.
- Headings: First name / Last name; a summary line "Employee | 62" above the table hides it.
- CSV: comma title lines above a tab table, or stray quotes, make the file unreadable.

### What passed (keep it passing)

Shared formulas; `SUM(B2:C2)`; rates above headings; merged groups with unmerged keys; semicolon
decimal-comma CSV; quoted thousands; a non-UTF-8 message; dates as text; ten malformed inputs,
nothing raised. Fitter: all zeros; negative rate; unrelated random numbers from 4 rows up; sum
with zeros filled. Timings on this computer: reader 5,000 × 80 with 38 formula columns 11.7 s;
numbers only 7.5 s; 6 sheets of 2,000 × 80 15.3 s.
