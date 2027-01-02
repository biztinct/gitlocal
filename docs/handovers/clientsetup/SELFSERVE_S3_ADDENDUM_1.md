# SELFSERVE S3 — addendum 1 to the brief (read after SELFSERVE_S3_HANDOVER.md; where they differ, this wins)

Written 2 January 2027, after four rounds on the reader.

## A. What already exists — build on it, do not rewrite it

- `pb_client_setup/models/pay_reader.py` (`read_pay_file`) and `models/pay_fit.py`, with
  `tests/pay_reader_cases.py` and `pay_fit_cases.py` (139 plain-Python tests, all passing) and
  the sample builder `docs/handovers/clientsetup/make_pay_samples.py`. Task 1.2 and task 2.5 of
  the brief are DONE. The docstring at the top of `pay_reader.py` is the contract.
- If a later task needs the reader or matcher to change, change it with a test that fails
  without the change, and keep all 139 passing.
- Tried on 40 real pay workbooks (layout facts only): 26 read, at most 10 notes on one file,
  no exception, 12 s for the largest. The 14 not read are mostly not pay tables.

## B. The reader is honest and correctable — the screens must use that

The reader cannot know every layout. It returns three things the first design did not have:
`warnings` (one line per kind, with counts), a `review` block (heading rows used; every column
with its kind and why; every row not taken as a person, with its row number and reason; the
first and last people; cross-foot and headcount checks) and it accepts `corrections` (heading
rows, key column, name column(s), per column use and label, per row person yes/no, totals
columns, decimal mark, number format). So:

B1. `pb.cs.pay.read` stores the reading AND the corrections a person made (who, when). "Read
again" always re-reads the kept file WITH the stored corrections.
B2. The administrator page gets a step **"Check what we read"** between "Your pay files" and the
draft scheme. One page, no drawers, in this order: the notes (warnings) as a short list; the
people count with the first and last three people; "Rows we left out" (row number, what it
holds, why; a tick "This is a person" per row) and, folded, "Rows we read as people" with a
tick "Not a person"; the columns as a table (heading, what we took it as, why; a small choice
to change it: pay / a detail of the person / leave out; rename); the three totals columns with
a choice to change each; decimal mark when the reader was unsure. "Read again" applies the
choices; "This is right" confirms the reading (who, when). The draft scheme (task 2) is built
only from confirmed readings. Private columns are listed by heading only, with no values and
no way to show them in this stage.
B3. A reading with `state = problems` shows the reader's plain message and, when the reader
returned a partial `review`, the same page so a person can choose the heading rows and columns
and read again.

## C. Every pay row must match a person (new safety net)

C1. After a reading is confirmed, each person row is matched to an employee of the plan's
company: by staff number (the Start pack's number), then by exact name when the number is
missing and the name is unique. Never a fuzzy guess.
C2. The page shows: matched · in your file but not in Payobook (row, key, name — choices: "pick
the person", "not an employee, leave out") · in Payobook but not in this file (listed only).
C3. The replay (task 3) runs for matched people only. Unmatched file rows are never silently
dropped: the replay result carries their count and the "matched" rule of SS-R11 counts people
in Payobook who appear in at least one confirmed month.
C4. A total or group row that slipped through as a person shows up here as "in your file but
not in Payobook": say so in the help line ("A row that is not a person? Tick 'not a person' in
Check what we read.").

## D. Base, versions, order

- Build on the stage-2 code (`pb_client_setup` 19.0.20.x). First version of this stage:
  `19.0.21.0.0`. New `depends` as in the brief (`pb_hr_payroll_formula`, `pb_scheme_map`,
  `pb_blueprint`).
- "Client applies" (stage 2) is switched off by a site parameter and is being reworked in
  another line of work: do not touch `models/client_apply.py`, `models/access.py`,
  `controllers/confirmation.py` or their tests. Pay answers filled by this stage are ordinary
  answers; our team applies them.
- One task per run, in order: task 1 (1.1, 1.3–1.6 + B and C above), task 2, task 3, task 4.
- No pay-file content goes to any AI service in this stage.
