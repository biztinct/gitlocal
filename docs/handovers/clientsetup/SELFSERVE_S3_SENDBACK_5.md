# SELFSERVE S3 — send-back 5 (task 1, database and screens)

Result of checking your task 1 work (snapshot `a8a604909`): the 140 database tests I ran pass
(your 7 `TestPayRead` tests, `TestStartPack`, `TestSetupPlan`, `TestMenuAccess`,
`TestStartFill`), the module upgrades from the released stage 2 with no error, and an independent
privacy review found **no path that leaks pay data**. Good work. The same review and a browser
walk found the faults below. Fix all of them, then go on to task 2 in the SAME run (section
"Then task 2" at the end). Report under "Send-back 5" and "Task 2".

Standing rules unchanged (no "Odoo" in anything a user sees, very easy English, no customer
names, nothing to any AI service, do not touch `models/client_apply.py`, `models/access.py`,
`controllers/confirmation.py` or their tests, do not commit or push).

## Must fix

M1. **Heading rows cannot be corrected when a private column's label changes**
(`models/pay_read.py` about lines 142–144). Row 2 holds "Bank details" above row 3 "Account
number"; the reader picks row 3; the reviewer enters "2, 3"; the private label becomes "Bank
details / Account number"; the re-read is refused with "Keep the private headings in place".
Keep the protection but aim it right: refuse only when a column that was private is no longer
private, or when the NEW label itself trips `pay_reader._sensitive()` (heading rows "1, 2" over a
person row would make the label "Bank account / 34561230429", which must still be refused and
never shown). Tests: one row → two rows with a bank column succeeds; heading rows placed over a
person row are refused and the value never reaches the page payload.

M2. **A wrong automatic match is invisible and cannot be undone** (`models/pay_read.py` about
lines 46–56, 185–192, 241; `static/src/pay_review.xml` about line 182). File staff numbers
1, 2, 3; the site uses 1, 2, 3 for other people; the row "1, May Tran" matches employee 1
"Bea Le"; the page shows only "Matched · N". Then the replay would compare the wrong person.
- Return the matched pairs: file row (staff number, name as written) ↔ employee (staff number,
  name). Names in the pair come from the name column only.
- Compare the names of every number match (same normalising as M3). Pairs whose names differ
  are NOT counted as matched: they are listed first, under their own heading ("The number
  matches but the name is different — check these"), each with: "Yes, same person", "Pick
  another person", "Leave this row out".
- Allow a decision on any automatically matched row (pick another person, leave out, undo).
- Confirmation is refused while any "name is different" pair is undecided.
- Show the matched list collapsed by default ("Matched · 212 — show"), searchable when long.

## Should fix

M3. **"Exact unique name" is not unique enough** (`pay_read.py` about lines 39, 167–170). With
"Kim Snow" and "KIM SNOW" both employed, a row with no number silently matches the first; an
archived namesake is ignored, which matters for past months. Match by name only when exactly one
employee of the company — archived ones included — has that name after normalising case,
runs of spaces and Unicode form (NFC; do not strip accents: "Le" and "Lê" are different names).
If the only holder is archived, offer it as a choice ("left the company") instead of matching
silently.

M4. **"Remove" keeps the original pay file** (`models/start_pack.py` about lines 318–321). The
reading is deleted but the workbook, with bank numbers, stays and can still be downloaded. For
pay files, removing the upload deletes the stored workbook and the reading's private attachment
in the same transaction. Test that both attachments are gone.

M5. **A file that is far too big is refused slowly** (`pay_reader.py` about line 1373): 50,000
rows / 8 MB took 28 s and about 290 MB before the clear "5,000 people" message, with the plan
locked meanwhile. Stop loading soon after the row limit is passed (read-only/streaming load, or
count rows from the sheet dimension or the XML before loading cells) and do the size refusal
before taking the plan lock. Target: under 5 s and under 100 MB for that file.

M6. **Repeated controls have no context for screen readers** (`pay_review.xml` about lines 61,
69, 103, 110, 191): "This is a person", "Use as", "Rename", "Pick the person" repeat with no row
or column. Give each an `aria-label` that names its row or column (translated).

M7. **Tests**: the other-company test uses a company the manager cannot enter, so it never
reaches the file-scope check. Add: a manager of two companies asks for company A's file while in
company B (refused); `/web/content/<id>` for the stored workbook and for the reading's
attachment as an ordinary employee, as a Payroll Manager and as a contact (who may read what:
state the expected result for each in the test name); number matches one employee but the name
belongs to another (M2); case twin and archived namesake (M3).

## From the browser walk

Walk on a local copy as an administrator, with a small invented file (two title lines, heading
row 3, ten people, a Total row; six rows with staff numbers, two with a name only, two unknown).
What works: way in (side menu "Check pay files", link on the Start pack), sheet and heading row,
"People · 10" with the Total row left out, private column hidden with no values in the page,
"Matched · 8" / "In your file but not in Payobook · 2", pick / leave out / undo saved across a
reload, corrections clear confirmation with a warning, confirm, remove, 390 px with no sideways
scroll, no forbidden words. Faults:

W1. **No totals on the check page.** The reviewer cannot check money. For every pay column show:
the sum of the people rows, the file's own total row value when there is one, and a tick or the
difference ("Gross pay: 133,450,000 — same as the file's Total row" / "… 1,200,000 less than
the file's Total row (row 14)"). Also show the headline three — gross, deductions, net — at the
top once the reader or the reviewer has said which columns they are. Use the `totals` and
`review` blocks the reader already returns; amounts are totals only, never a person's pay.

W2. **A file whose formulas have no saved results is refused with the wrong words.** The chip
says "We could not read this file" although people and columns were read, and "Open this file
in Excel, save it, and upload it again" is not enough for a newcomer. Say what happened and
what to do: "This file has formulas but no saved results, so we cannot see the amounts. Open it
in Excel, Google Sheets or LibreOffice, save it, and upload it again." Use a calmer state
("Needs a re-save") and keep showing what was read (people count, columns).

W3. **Nothing outside the check page says a file was checked.** After confirming, the Start pack
row and the administrator's plan/files area still say only "Read: 10 people, 4 pay columns".
Show the state in both: "Not checked yet" (with the link) → "Checked by <name> · 2 Jan 2027".
The contact sees only "Checked" / "Waiting for a check", no name.

W4. **The notes are unclear and one is wrong.** "3 cases. Row 10 'Sari Wulandari' may be a total,
not a person. Check it. See the review for the others." The row is an ordinary person with no
staff number; "3 cases" means nothing; there is no "review" to see (this page is the review);
the note stays after confirming. List every case on the page itself, each with its row and its
own plain sentence and, where a choice exists, the control beside it ("Row 10 has no staff
number. We matched it by name." / "… We could not match it."). A note that the reviewer has
dealt with disappears or shows as done. Check that no note shown to a CONTACT carries a name
or a value (positions and counts only) and add a test for it.

W5. **Wrong message for a bad file on the Start pack pay step**: "Choose a PDF, Excel or Word
file, or a JPG, PNG or WebP picture." contradicts "Keep up to six Excel, CSV or PDF files."
Give the pay step its own message naming Excel and CSV (and PDF only if the step really keeps
PDFs; say they are kept but not read).

W6. **Contrast 1.74:1** on the grey hint text inside the boxes of the check page (placeholders /
hints). At least 4.5:1 everywhere; use the module's existing text tokens.

W7. **"Pick the person" list**: several identical entries with nothing to tell them apart. Each
choice shows name · staff number (when there is one) · department · job, and the list is
searchable by name or number.

W8. **Words**: the month shows as "2026-11" (show "November 2026", in the user's language); the
left-out row reads "Row 14 · Total / Total" (say "Row 14 · Total row"); the page is called
both "Check pay files" and "Check what we read" (one name: "Check what we read" for the page
and the link; the side menu may say "Check pay files" only if the page heading explains it).

W9. **Heading font** on the check page is Inter while the plan and Start pack headings use
Manrope. Use the same heading classes as `static/src/plan.xml`.

W10. **Keyboard**: the "This is right" button was not reached with Tab. Every control must be
reachable in reading order; and the empty state ("Add a past pay file in Start pack first.")
needs a link to the Start pack.

W11. The walker did not find a "Check what we read" button on the plan screen's files area,
although `static/src/review.xml` has one. Make sure it shows for a pay file with a month, for
the people allowed to open the page.

## Then task 2 — a draft pay scheme from the reading

When the items above are done, do **task 2** of `SELFSERVE_S3_HANDOVER.md` as amended by
`SELFSERVE_S3_ADDENDUM_1.md` (the addendum wins; sections A and D say what already exists and
the order). Task 2 uses only readings that a reviewer has confirmed, and only the pay rows that
are matched to a person (M2: undecided pairs are never used). Keep task 3 (replay) and task 4
for later runs. Say in the report exactly what you could not run.
