# SELFSERVE S3 — Payroll replay: pay set-up from the client's own pay files (brief for the builder)

Read first, in this order: `SELFSERVE_PROGRAM.md` (rulings SS-R1…R11, especially R3 and R11),
`SELFSERVE_S3_FACTS.md` (verified facts with file:line — do not work them out again),
`docs/FORMULA_ENGINE_CONVENTIONS.md`, `CLIENTSETUP_LEDGER.md` rows SS-L1 onward, and the mock-up
`docs/design/client-setup-selfserve-poc.html` (tab "3 Start pack and replay", step "Payroll
replay").

**This stage has four tasks. Do ONLY the task named in the message that started you, then stop
and write your section of `SELFSERVE_S3_REPORT.md`.**

## The idea in five lines

A new client keeps past pay workbooks in the Start pack (their own Excel, their own layout, with
their formulas and real numbers). We read each workbook without asking for colours or a special
layout, turn its columns into a DRAFT pay scheme (typed values become inputs, formula columns
become rules), then work the scheme out again for every person in every uploaded month and compare
with the client's own numbers. Differences are grouped into a few causes, each with a suggested
fix. When every person matches in at least one month, our administrator signs the draft off.
**Nothing in this stage creates a payslip, a contract, a person-to-scheme link or an active
scheme, and nothing from a pay file is sent to any AI service.**

## Standing rules (they bind every line you write)

- Do not commit, push, deploy, or start other agents. Work only in the folder you were started in.
- Never the word "Odoo" in anything a user can see. Technical identifiers stay as they are.
- Every user-visible string is very easy English, in the words of the screen ("pay scheme", "pay
  file", "pay run"); no rule codes, no question codes, no words like "shadow", "overlay",
  "cluster", "fit" on screen. Every new string ships in English, `vi_VN` and `id_ID`.
- Shared screens carry no customer name. Examples and tests use invented names (the made-up
  company is Orchid Works) and invented amounts.
- Payobook look: Guided Studio classes (`pbgs-*`, `cs-*`), Lucide icons, no emoji, no gradients,
  contrast at least 4.5:1, keyboard focus visible, no horizontal overflow at 390, 780, 1280 px.
  After every action the screen shows the new state without a reload.
- **Pay data is private.** Pay values and people's names from a pay file: never in a log line, an
  error message sent to the browser of someone not allowed, an AI prompt, a test fixture copied
  from a real file, or the report. Bank account numbers and tax or ID numbers found in a pay file
  are never stored: the reader drops those columns' values and keeps only "this column exists".
- Where the code lives: `pb_client_setup` (add `pb_hr_payroll_formula`, `pb_scheme_map` and
  `pb_blueprint` to its `depends`; all three are installed on every database). **Do not change
  `pb_hr_payroll_formula`, `pb_formula_studio`, `pb_blueprint` or any other module**: call their
  existing functions and models. If you believe a change there is unavoidable, stop and say so in
  the report instead of making it.
- The pay scheme this stage builds is always in state `draft` (or `validated` after sign-off,
  through the engine's own transition). Never `active`.
- A site that is live closes these screens like the Start pack.
- Pure logic (the reader of task 1, the number matching of task 2) is plain Python with no
  database, so you CAN run its tests here: do so and paste the result line.
- Report: at most 300 words per task plus lists.

---

## Task 1 — Read a pay workbook (hard: any layout, no colours)

**Goal.** Given one kept pay file and its month, produce a structured reading of the pay table:
who is in it, which columns are typed and which are worked out, and the formulas.

1.1 **The month.** `pb.cs.upload` gets `pay_month` (Date, first day of the month). On the Start
pack pay step every kept file asks "Which month is this file for?" (month and year). Two current
files cannot have the same month. The sentence "We store them here without reading them." is
replaced by "We read Excel and CSV files to rebuild your pay. Nothing is sent outside Payobook."

1.2 **The reader** — plain Python (`models/pay_reader.py`), no database, never raises (it returns
problems in plain words). Input: the file bytes and name. `.xlsx`: read twice (formulas and
stored values). `.csv`: values only. `.xls` and `.pdf`: not read ("Kept for the Payobook team. We
can read .xlsx and .csv files ourselves."). Limits: 20 sheets, 5,000 person rows, 300 columns, a
time budget; over a limit it stops with a clear problem.
Output, for the sheet it picks (the one with the most person rows × number columns; the other
candidates are listed so a person can pick another):
- **Heading rows**: one to three rows, merged group headings included (label = "Group /
  Heading"); title rows above are skipped. No colours needed. A defined name `PayrollHeader` wins.
- **Person rows**: rows with a person key. Sub-heading rows, blank rows and total rows are left
  out (a row named Total / Tổng / Jumlah…, or whose numbers equal the column sums).
- **Identity columns** by heading synonyms in en / vi / id: staff number, name, department, job,
  and the private ones (bank account, tax number, ID number: values dropped, 1.5).
- **Every other column** gets a kind: `typed` (a typed number in most rows), `same` (the same
  typed number for everyone), `formula` (a formula in at least 60% of person rows), `mixed` (a
  formula in most rows and a typed number over it in some: keep the list of those rows), `text`,
  `empty`.
- **For a formula column**: the formula in row-relative form (same-row references become column
  references; a fixed cell such as `$B$2` becomes a named fixed value with its stored value and
  the label found next to it; a reference to another sheet keeps sheet and range; a defined name
  is resolved to its cell or range), the number of different formula shapes among the person rows
  (the main shape plus the rows that differ), and the functions used.
- **Totals**: which columns are Gross, Total deductions, Net, Employer cost — by heading synonyms
  and by arithmetic (Net = Gross − Deductions within 1 in almost every row).
- **Values**: the stored number of every number cell per person row. When a workbook has no
  stored values (never calculated), the problem is "Open this file in Excel, save it, and upload
  it again."
- **Problems**: a list in plain words (no person key found, two tables on one sheet, …).

1.3 **Stored reading**: model `pb.cs.pay.read`, one per pay upload, deleted with it: state
(`read`, `problems`, `not_read`), the sheet, counts (people, columns by kind), problems, the
column list with kinds and formulas, and the per-person values kept as a private attachment (not
as rows). People are matched to employees of the plan's company exactly as the People file does
(staff number, ignoring case and spaces, then the badge form); the reading keeps matched and
unmatched counts and, for administrators, the unmatched keys.

1.4 **When it runs**: when the month is saved (and again on "Read again" or when a person picks
another sheet). On the client's pay step each file then shows "Read: 62 people, 41 pay columns" /
"We could not read this file: <reason>" / the kept-for-the-team line.

1.5 **Who may see what.** The reading's numbers and names: `base.group_system` and the product's
payroll manager group only (find its XML id; say which). A client contact sees counts and
problems only, through the existing narrow Start pack service; task 4 adds the two people who may
see differences.

1.6 Tests (run them): a generator `docs/handovers/clientsetup/make_pay_samples.py` builds
invented Orchid Works workbooks at test time (never commit a workbook): (a) a plain table, one
heading row; (b) title rows, two heading rows with merged groups, a total row, a second small
table below; (c) Vietnamese and Indonesian headings; (d) formulas: sum of allowances, a rate in a
fixed cell with a cap (`MIN`), nested `IF` tax brackets, `ROUND(x,-3)`, a `VLOOKUP` to a rate
sheet, a defined name; (e) a typed number over a formula in three rows; (f) no stored values;
(g) a CSV; (h) bank account and ID number columns (values must be absent from the reading);
(i) 5,001 rows. Each asserts the reading.

---

## Task 2 — A draft pay scheme from the reading (hard)

**Goal.** One draft pay scheme per plan, built from the readings, with every column accounted
for: converted, matched from the numbers, or listed as "needs a rule".

2.1 **The draft.** A draft `hr.formula.config` for the plan's company, created the way the guided
wizard creates an empty draft (FACTS C: `bp_start`, `template_key='excel'`) or the engine's own
create path; named "Draft from your pay files". The plan keeps the link. "Build again" replaces
the draft's rules only while nobody has changed the draft by hand since the last build (keep a
fingerprint of the rules); otherwise it asks before building a second draft beside it.
2.2 **Columns → rules** (`hr.formula.rule`, the types the engine has for input, constant,
formula): code made from the heading under the conventions (underscore-free, unique, diacritics
removed, a sensible length); name = the heading; order = column order. `typed` → input; `same` →
constant; fixed cells → constants named from their label; `formula` → formula; `mixed` → formula,
with the typed rows remembered as hand-typed (task 3 uses them).
2.3 **Pay role** of each rule (earning, deduction, employer cost, information — use the engine's
own `pay_role` values): from group headings and synonyms, and from the arithmetic of the totals
(added into Gross, subtracted into Net). Unknown → information, listed for a person to decide.
2.4 **Formulas** go through the engine's own converter and checker (FACTS B: supported functions
table, `converter.py`, `validator.py`) with a column → code map. Several readings (months) must
agree on a column's formula; where months differ the newest month wins and the difference is
listed. A lookup to a small rate table on another sheet (at most 200 rows, ascending thresholds)
becomes the product's own bracket form when the engine can hold it (`BRACKET`: find out how it
takes its table); otherwise "needs a rule". Anything the checker refuses (functions outside the
table, text joining, a lookup whose key would be dropped) is **not** converted: the column
becomes an input fed from the file, so the rest can still be checked, and is listed under "needs
a rule" with the reason in plain words.
2.5 **Matching from the numbers** (`models/pay_fit.py`, plain Python, no database) for every
"needs a rule" column, and for `typed` columns that look worked out. Over all person rows of all
months, try in this order and stop at the first that explains at least 95% of rows within the
tolerance of FACTS D: the same number for everyone; equal to another column; a rate × a column;
a rate × the smaller of a column and a cap; a rate × (a column − a floor, not below zero); a sum
or difference of up to four other columns; one of the above rounded (to 1, 10, 100, 1,000, up or
down). The result is a **suggestion** with its evidence ("8% of Basic pay, capped at 36,000,000 —
matches 58 of 60 people in 3 months; not matched: 2 people"), never applied by itself. Accepting
it writes a formula rule on the draft. Keep the search bounded (say how).
2.6 **The account** returned for the screen: for every column — converted / suggestion waiting /
accepted suggestion / needs a rule (reason) / person detail / left out — plus the counts.
2.7 Tests (run the plain-Python ones): each shape of 2.5 found on invented numbers with noise in
5% of rows; nothing suggested on random numbers; codes obey the conventions with Vietnamese
headings and duplicates; the samples of 1.6 (d) convert as expected; a build, a hand change,
"Build again" asks; the draft is never active; no other module's file changed.

---

## Task 3 — Replay and differences (hard: this is the proof)

**Goal.** Work the draft scheme out again for every person in every read month and compare with
the file, then explain the differences.

3.1 **How it is worked out**: the engine's side-effect-free path
`_evaluate_config_overlay(config, inputs, overrides)` (FACTS E): inputs = the person's values of
the input columns for that month; no payslip, no contract, no write on any rule. Before the run,
check every rule once: a rule that cannot be worked out is reported as "This rule could not be
worked out" with its column, and is not counted as a money difference (the engine turns a failing
rule into 0; do not let that hide).
3.2 **What is compared**: every formula column, person by person, month by month, within the
engine's tolerances (`formula_engine/comparison.py`); and Gross, Total deductions and Net against
the file's own total columns, using the pay roles the way the product's pay totals do (FACTS F).
3.3 **Stored result**: `pb.cs.pay.replay` (one current run per plan: the draft, the months,
counts, who ran it, a fingerprint of the rules), `pb.cs.pay.replay.line` (one person in one
month: matched employee or the raw key, the compared numbers kept privately, state `match` /
`differs` / `exception`, exception note and who), `pb.cs.pay.replay.cause` (see 3.4). Same access
rule as 1.5.
3.4 **Causes.** A difference in a column whose own inputs matched is a **root** difference;
differences downstream of it (Net differs because tax differs) are folded under it and not
counted again. Root differences are grouped, per column, into causes with a plain label, the
number of people, the months, the typical size, and a suggestion where one exists:
- "Rounding" — small, same direction for most people: try the rounded forms of 2.5 and show the
  one that closes the gap.
- "Typed by hand in your file" — only the rows remembered in 2.2: suggest keeping them as
  exceptions.
- "Part of a month" — only people who joined or left in that month (dates from the employee
  record when present).
- "A limit" — a cap or floor closes the gap (2.5).
- "Not explained" — with the people, largest first.
3.5 **Trying a fix** re-runs with `overrides` and writes nothing: the screen shows "With this
change 60 of 60 people match." **Using a fix** writes the rule on the draft (draft only) and runs
again. An exception on a person needs a note.
3.6 **The rule for "matched"** (SS-R11): a person is matched when in at least one month every
compared column and Gross, Deductions and Net are within tolerance. **Sign-off** is allowed when
every person in the files who is an employee is matched or carries an exception with a note, no
rule fails, at least one month was replayed, and every person in the files who is not an employee
has been looked at ("Leave out", with a reason). Sign-off: `base.group_system` only in this
stage; records who, when and the summary; moves the draft to `validated` through the engine's own
transition (never `active`); any later change of a rule shows "Changed since sign-off" and the
sign-off must be given again.
3.7 Tests: the samples of 1.6 replay to a full match after the expected suggestions; a rounding
cause; a hand-typed cause; a failing rule is reported and not counted as money; downstream
differences are folded; try-a-fix writes nothing (assert no write on `hr.formula.rule`); sign-off
refused in each missing condition; nothing creates `hr.payslip`, a contract, `pb.person.scheme`
or an active scheme (assert counts before and after); a contact cannot read a line or a reading
by RPC.

---

## Task 4 — Screens and the client's part (routine after 1–3, but every word matters)

4.1 **Administrator page "Pay from your files"** in Client set-up, Guided Studio layout (steps on
the left, the work in the middle, progress and a worked example on the right), five steps:
1. **Files** — each file, its month, "Read: 62 people, 41 pay columns", pick another sheet,
   problems, people in the file who are not employees.
2. **Columns** — every column with what we think it is ("Person detail", "Typed each month",
   "Same for everyone", "Worked out by a formula", "A total") and its pay role ("Adds to pay",
   "Taken from pay", "Paid by the employer", "Information only"), both changeable; the "needs a
   rule" list with each suggestion and its evidence, "Use this" / "Not right".
3. **Draft pay scheme** — what was built, in words; "Build again"; a link to open the draft in
   the formula screen.
4. **Check against your files** — per month "58 of 60 people match"; Gross, Deductions, Net
   totals, file against rebuilt; the causes with "Try this fix" / "Use this fix"; per cause the
   people and their numbers; exceptions.
5. **Sign-off** — the conditions of 3.6 as a checklist, then "Sign off this pay scheme".
Rule codes appear only inside a folded "For the formula team" part.
4.2 **Client's side.** On the Start pack pay step: the month and the reading line (task 1). On
the client's home: a card "Your pay, rebuilt from your files" — "58 of 60 people match for March
2026." and "Questions for you (3)". Questions are made from what a client can settle in plain
words, one per item: an unknown pay role ("Is 'Fuel allowance' added to pay or taken from pay?"),
a column that needs a rule ("How is 'Seniority bonus' worked out?" with the suggestion as the
first choice: "8% of Basic pay — yes, that is right"), a hand-typed value ("3 people have a typed
amount for 'Tax' in March. Is that on purpose?"). Model `pb.cs.pay.ask` (text, choices, answer,
who, when); an answer updates the column or the cause and shows in the administrator's page.
The main contact and the owner of the Payroll topic — nobody else among the contacts — may open
"People who do not match yet" with names and the two numbers.
4.3 **Questions filled from the pay files** (`fill_source = pay`, the stage 1 fill mechanism:
unchecked answers, "Looks right" / edit / "Start empty instead"): fill, where the readings give
real content, PY-06 (what makes up pay), PY-07 (allowances and what earns each), PY-08
(deductions and their order), PY-13 and NS-12 (which values are typed each month), AT-06 (working
days per month, only when a clear fixed value exists). Leave the others.
4.4 Tests: page routes for administrator, main contact, Payroll topic owner, another contact
(refused for names and numbers), a contact of another company; the questions and their effect;
filled answers; translations load; counts update without a reload.

---

## Versions

`pb_client_setup` → `19.0.21.0.0` at task 1, patch bumps after.
