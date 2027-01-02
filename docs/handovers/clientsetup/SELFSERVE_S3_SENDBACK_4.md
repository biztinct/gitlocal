# SELFSERVE S3 — send-back 4 (reader: verification of round 3)

All listed cases of send-back 3 now read correctly and the speed targets are met. A verifier
found two regressions that hit ordinary files, and near neighbours that are still silently
wrong. This is the last reader-only round: after it the database and screen parts are built, so
prefer **general rules by evidence** over longer word lists. Rebuild script for the faults:
`/private/tmp/claude-502/s/508092426604/scratchpad/verify4/rebuild.py`. R = `pay_reader.py`.
Report under "Send-back 4".

## Regressions — fix first

A1. **An unlabelled typed total row makes the whole sheet unreadable.** `E1|An|1000|10`,
`E2|Bo|1100|20`, then `blank|blank|2100|30` → "We could not read this sheet" (or another month
is read instead, with only a "skipped sheet" warning). R1155 calls `key.split()` on None; same
in CSV and name-only sheets. Fix it, and as a rule: **no exception inside the row pass may
lose the sheet** — a failed reading still returns the `review` built so far (headings, columns,
rows with reasons) so a person can correct it.
A2. **Any whole number of 8 or more digits in a formula, fixed cell or rate table is hidden as
private.** `=MAX(0,C2-11000000)*5%` → `C2-"[private]"`; a 46,800,000 cap and bracket limits of
10,000,000 and 30,000,000 come back null; `show_private` does not bring them back (R1211,
R1214). These are the ordinary tax and insurance limits; the rules cannot be replayed without
them. **Rule:** a number used in arithmetic or a comparison (+ − × ÷, <, >, MIN, MAX, ROUND,
IF conditions), or held in a cell that a pay formula uses that way, is an amount and is never
masked. Mask inside formulas and fixed cells only: e-mail addresses; quoted digit strings of 7
or more digits (with or without dots, spaces or dashes); passport-like quoted codes (letters
and 6 or more digits); and a fixed cell whose own label is a bank, identity, tax-number or
phone word.

## Silent faults — fix by evidence

B1. **A person's name decides their fate.** A name cell exactly `Ho`, `Hồ`, `Ma`, `Mã` is read
as a heading row (R612–616): the last person vanishes with the Total row, or everyone after
that row is lost. Names starting with a total word (`Tống Thị Hoa`, `Công Văn Minh`,
`Tong Ah Kow`, `Sum Wai Keung`, `All Bright`) are dropped as totals on name-only sheets or when
the person has no staff number (R169, R1149). On a name-only sheet with round salaries, 39 of
600 single-word names were left out as summaries.
**Rules:** (1) a row below the first person row is a heading only if MOST of its cells repeat
the heading row's cells — one matching cell is never enough; (2) a row is a total only on
number evidence — its amounts equal the sum of a run of neighbouring people (tolerance as in
send-back 3) — or when its label is a total word AND it has no running number AND its amounts
are at least as large as every person's in most columns; a label alone never removes a row
that sits between people and has amounts like theirs; (3) a single person equal to one
neighbour, or to the sum of two neighbours in fewer than most columns, is a person.
B2. **A group row with both a code and a name** (`D01 | Marketing | 2100 | 30` above its two
people) counts as a person: the number evidence of B1(2) applies whatever the row holds.
B3. **The wrong sheet wins**: a typed payroll of 40 people with gross, deductions and net
loses to a `Bank` sheet whose net pay is `=March!F2` (R1807). Score by pay content: the number
of recognised total columns (three beat one), pay columns and people; a sheet whose formulas
only point at another sheet is a copy of that sheet and loses to it. When two sheets are
close, say which was read.
B4. **Money text in other currencies**: `PHP`, `MYR`, `THB`, `AUD`, `A$`, `US$`, `HK$`, `Rs`,
`₱`, `฿`, `đồng`, a currency inside brackets `(SGD 500)`, the en-dash minus. **Rule:** strip any
leading or trailing run of letters or currency signs of up to four characters around a
well-formed number. A column whose cells are mostly such text is money whatever its heading
(no silent case under `Incentive`, `Phụ cấp`, `Thưởng`, `Hoa hồng`, `Lembur`, `Claims`).
`number_format: "number"` must force the column to be read as numbers, with the cells that
still fail listed.
B5. **Private numbers of 7–8 digits returned as pay**: `CPF No`, `EPF Member No`, `PF No`,
`IC No`, `Mã BHXH`, `BHXH No`, `Tax file no.`, `SĐT`, `Điện thoại`, `Tel`, `Contact no`,
`No HP`, `WhatsApp`, `Năm sinh`, `Birth year`; `Number` under a merged `CPF`, `EPF`, `Thuế`,
`Bảo hiểm`, `Contact`. **Rule by evidence as well as words:** a column is an identifier, not
pay, when its heading has a number word (`No`, `No.`, `Number`, `Số`, `Mã`, `Nomor`, `ID`,
`#`) or a contact word, AND its values are whole, mostly distinct for every person, used by no
formula and part of no total. Such a column is `private` with the usual warning and
`show_private` to bring it back. (Keep `Phone allowance`, `Insurance`, `Tax`, `BHXH` amounts.)
B6. **Half a name**: `Họ và tên đệm | Tên`, `Họ đệm`, `Họ lót`, `Surname | Given names`,
`Family name | Given name(s)`, a middle-name column → only one part. Join every name-part
column in sheet order (family-name-first for Vietnamese headings, as written otherwise), and
let `name_column` take a list of columns.
B7. **Same-row links to another sheet**: `=Timesheet!B2`, `=C2*Timesheet!B2` → `Timesheet!B`
with nothing in `fixed` and no warning. Read the other sheet's column for the people's rows as
an input column (label from that sheet's heading, kind `typed`, marked as from the other
sheet); when the rows cannot be lined up, warn and name the cell.
B8. **Position pay with `-` for none**: `Chức vụ` with two amounts and four dashes stays a
person detail. Dashes and blanks count as "no amount" when testing whether a column is money.
B9. **Unit rows** other than VND / USD / SGD / RM / IDR (`Rp`, `MYR`, `S$`, `THB`…) still lose
all totals: a row under the headings whose cells are all currency or unit words is a unit row.

## Calm on ordinary sheets

Ten of twenty clean sheets still warn. Remove: a total row rounded to whole money over people
paid in cents; "We kept 'Phone allowance'"; "We skipped sheet 'Rates'" / 'Notes' (a sheet with
no people is not a skipped month); "could not find the net pay column" on a sheet that has no
deductions either; "We stopped at the signatures"; the private-number notice on an 11,000,000
allowance. A clean ordinary sheet gives zero warnings: add ten such sheets as tests.

## Time

- `_nearby` (R1041) never checks the clock: a name-only sheet with one plus-and-minus column
  took 161.6 s for 5,000 people against the 45 s limit. Bound the search and check the clock.
- Fitter: 60 columns × 5,000 stops with 5–7 columns "out of time" and more than 15 s unused.
  Spend the time left on a second pass over those columns.

## Keep

Everything that passes today (the 124 tests; the verifier's list: items 6 and 10 of send-back
3, corrections echoed and never raising, one grouped cross-foot warning, people with both a
staff number and a name never dropped for equal or half pay, timings).
