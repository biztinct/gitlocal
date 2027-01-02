# SELFSERVE S4, task 3: PayAI on the pay pages (our administrators only)

This branch (`selfserve-s4j`) joins stage 3 (pay from the client's files) and the PayAI card.
Build task 3 of `SELFSERVE_S4_HANDOVER.md` (3.1 to 3.6) with the changes below. Where the two
differ, this file wins. Read `SELFSERVE_S3_REPORT.md`, `SELFSERVE_S4_REPORT.md` and the code
(`models/pay_read.py`, `pay_words.py`, `pay_scheme.py`, `pay_compare.py`, `pay_draft.py`,
`reader.py`, `reading.py`, `payai.py`) before writing anything.

## What the administrator gets

1. **"Ask PayAI about these columns"** in "Check what we read", shown only when columns are
   still unplaced. For each such column: one plain sentence on what it seems to be; adds to pay /
   takes away / company cost / information only; which standard pay item it looks like, or "We
   cannot tell". Each line has "Use this" and the normal choice beside it. Nothing is placed
   without a press, and there is no "use all".
2. **"Explain this difference"** on a cause in the comparison. Two to four short sentences: what
   the file does that the draft does not, and which of the OFFERED fixes fits. Text only. It can
   name only fixes the page already offers; an unknown fix is dropped.

Both use the day's reading limit, the time limit, the lock rules and the language rule of task 4.

## What leaves the site

P1. One function builds the package; `ReadingRequest` stays the only way out. No other code path
may send pay data. Both settings pass every piece of text (heading, fixed label, sheet name,
formula text, cause text) through the same gate as the questions: known words, the exact listed
phrases and small rule numbers only. Anything else becomes a neutral mark, for example
"[hidden word]". A heading that is a person's name, a staff number or a bank name therefore never
leaves, in either setting.
P2. *Formulas and headings only* (default): gated headings, column kinds, row-relative formulas,
counts. Constants inside formulas: only those that are rule numbers by the gate; every other
constant is "[number]". No cell values. Sheet and file names are replaced with "Sheet 1", "File 1".
Group counts smaller than 5 are sent as "fewer than 5".
P3. *Whole workbook, private details hidden*: the above plus at most 20 people rows, number
columns only. People are "Person 1…" in an order that is not the file's order. Every column that
is private, free text, unplaced text, or looks like an identifier (stage 3's own tests of a column,
plus: integers of 6 or more digits that are nearly all different and are not placed as money) is
dropped, and the package says how many were dropped. Dates become month and year. Amounts stay.
P4. The setting is read on the server at the moment of sending, never taken from the browser. If
it changed since the package was shown, nothing is sent and the new package is shown.
P5. **Show before sending**, every time the package differs from the last one this administrator
approved for this file: the exact text that will be sent, first 20 lines, its size, "Send to PayAI"
and "Cancel". The press carries a server-made token bound to the package, the user, the company
and the setting. A press without it, or with an old one, sends nothing.
P6. Record each send (file, setting, who, when, size, a keyed digest; not the package). Short
history on the page, for our administrators only.
P7. Who: full administrators of this company, on a plan that is not live. The client, the
client's administrator, analysts and managers never see these buttons, and a direct call from
them is refused before any work.
P8. What comes back is untrusted: plain text only, length limits, fixed choices checked against
the lists the page offers. It never writes a setting, a formula or a column choice by itself.
P9. No PayAI, no connection or the limit reached: the buttons are not there, or say so in one
line. The pay pages work fully without them. With PayAI off, query counts equal this branch's start.

## Tests

- The planted-data test of 3.3 in both settings, with Vietnamese, Indonesian, Malay and English
  invented names, and values placed in: headings, sheet names, file names, fixed labels, formula
  strings, comments, hidden rows and columns, number-stored IDs, merged titles above the table.
- P4, P5 (missing, old, other user's, other company's token), P7 for each role by direct call,
  P8 with hostile replies (HTML, a fix that is not offered, a column that does not exist).
- Write the package builder so it runs without a database, with its tests in the same style as
  `tests/pay_reader_cases.py`.
- Easy English, Vietnamese and Indonesian for every new string. Never "Odoo" in them.

## Report and stop

Add a "Task 3" part to `SELFSERVE_S4_REPORT.md`: what changed, weak places, what you could not run.
No customer data, no real names, no list of leaks found in tests. Then STOP.
