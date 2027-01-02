# S1 Task 2 — corrections, round 2 (second independent check)

Round 1 fixed 16 of 18 items cleanly. Two corrections introduced new faults (both followed the
round 1 wording, which is tightened here). Clean and not to be reworked: authorisation, company
scope, request input, SQL, error handling, messages, translations.

The `test_12` failure was the fixture (`ONE` has three values, so "Ignored" fell under the
manager column): `ONE + ['', 'Ignored']`. If you already fixed it, nothing more to do.

## Must fix

M1. **Undo must never overwrite or delete a real change made by a person** (`start_changes.py`,
    the ignored-column rule near lines 40-41 and 253-254). "Stored, computed, no inverse" also
    covers fields people edit (coach, leave approver, expense approver, legal name, the version's
    structure type, calendar hours, partner language…). New rule:
    - ignore ONLY fields that are computed AND read-only (`field.compute and field.readonly`),
      plus one named constant of bookkeeping columns (`write_date`, `write_uid`, and the
      `pb_paid_by_*` columns the nightly job writes). Every exclusion in the constant has a
      comment saying which job writes it;
    - because `write_date` is out, attachments stored on a field (photo, ID scan, permit: those
      with `res_field` set) must be compared too: record at confirm, per tracked record, the set
      of (field name, checksum); at Undo any difference blocks ("files were added or changed");
    - tests: after confirm, (a) an administrator changes a person's leave approver → Undo is
      refused and nothing is restored; (b) an ID scan or photo is added to a created person →
      Undo is refused and the person and the file stay; (c) the nightly job alone → Undo works.
M2. **A client's own file must never be taken for our template** (`start_files.py`, recognition
    near lines 209-217, 256). One cell equal to a key ("staff", "manager", "job", "level" are
    ordinary words) is not evidence. New rule: a key row is a row within the first 15 rows with at
    least three non-empty cells of which at least 60% are exactly our keys. Only then is the file
    our template; the key row is never imported, wherever it sits, and the row right after it is
    skipped only when it is still our untouched example (in any of the three languages). With no
    key row the file is the client's own: every row under the heading row is a person.
    Tests: own file whose first person has the job title "staff" (and another with "manager") keeps
    every row; our template with the hidden key row deleted reports the example clearly or skips
    it (it must not become a person silently); our template with a title row added above.

## Should fix

S2. **Calendar workbook with a sheet deleted**: "Days off" rows must never be read as shifts.
    Tell the two sheets apart by keys that only one of them has (first day / starts), not by the
    shared `name` key. A missing sheet means nothing for that part, with one quiet line.
S3. **A matched person is not "already used"** (`start_people.py` near line 193): run the
    reserved-number check only for rows that would CREATE a person. Test: an active person plus an
    archived earlier record with the same staff number (a rehire) → the file matches the active one.
S4. **Archived sub-departments**: the head count for "Remove" and the apply check must walk
    archived departments too (`active_test=False`, `child_of`). A department above any department
    that still holds active people is never offered and is refused at apply.

## Decisions on the reviewer's notes (final)

N1. **Other companies in the same database.** Only the badge code (`barcode`) is unique across the
    database. A staff number held in ANOTHER company is not a problem and is never mentioned: the
    person is created, and when the badge form is taken the badge stays blank (counted in the
    quiet note). Inside the SAME company: a number held only by an archived person, used for a new
    row, is a row problem ("This staff number belonged to someone who has left. Ask your
    administrator.").
N2. **Matching by badge form** is allowed only when the existing person has no `employee_id`
    (older records that only have a badge). "1-23" must not match a person whose `employee_id` is
    "12-3".
N3. **Case and spaces**: staff numbers match ignoring case and surrounding spaces ("sp-001" is
    "SP-001"). The spelling already on the record is kept.
N4. **Archived job with an active twin**: match the active job, no problem shown.
N5. **"Not used" columns** are not checked for length, formulas or dates. The credentials check
    still reads every cell.
N6. **5,000 people**: write manager links in groups (one write per manager), not one per person.

## Tests that must fail when the protection is removed

- the `child_of` check at apply (reach it by changing the tree between read and confirm);
- the `company_ids` check on the file route (a staff user sends a company they are not allowed in);
- the nightly-job test must not skip itself silently: if the scheme map is absent, simulate the
  same column writes directly.

Keep the version. Do not commit, push, deploy or start other agents. Append
"Task 2 · round 2 corrections" to the report.

## From the browser walk (a client and an administrator, on a company with 700 people)

W1. **Undo refused straight after a confirm**: "Departments used by timesheets: 4. Nothing was
    removed." Cause (verified in the database): creating the six people made the system write 18
    "Time Off" timesheet lines (`account.analytic.line`, public-holiday lines, three per person,
    same second as the confirm) that point at the new people and departments. Records the system
    itself writes as a consequence of the confirm are part of the confirm, not outside use. At the
    end of `apply_people`, run the same reference scan as `_check_references` and record every
    row that already points at a created record (model and ids, with its mark) as "came with this
    file". Undo removes those rows first when unchanged, and only rows that appeared LATER (or
    were changed) count as blockers. Test with the timesheet-holiday module's lines when that
    model is installed, and with a simulated dependent otherwise; a timesheet line a person adds
    afterwards still blocks.
W2. **"Remove" boxes start UNTICKED** (this replaces brief 2.5 and round 1 item 12): on a company
    that already has departments, one press would have hidden 12 of them. Nothing is ever
    pre-ticked; the page shows only the client's own saved choice. Add one plain line above the
    list: "Tick a department only if you no longer use it."
W3. **A newer file hides the confirmed one.** When the current file is not confirmed but an earlier
    file was, the People card keeps a line: "Confirmed earlier: <file> · <who> · <date> · N
    people" so nobody thinks the people are gone.
W4. **Totals that read as a contradiction**: "People staying the same 0" above "People staying as
    they are · 704". Use: "In your file, no changes" for the first and "Already here, not in your
    file · kept" for the second.
W5. **Configure screen shows "Select at least one answer first." as soon as it loads**, before
    anything is pressed. Find whether the Start pack block triggers it; nothing may show on load.
W6. **Problem wording** (easy English, say what to do):
    - manager loop: name the people ("Tomas Reeve and Mira Halden report to each other. Change
      one manager.");
    - date: show what was read ("We could not tell if 03/04/2026 is 3 April or 4 March. Write it
      as 2026-04-03 or 2026-03-04.");
    - "Check the staff numbers. More than one match was found." → say with what ("Two people
      already here have this staff number. Ask your administrator.");
    - "1 people" → "1 person" (proper plural forms in all three languages);
    - Calendar card: "Check the public holidays." shows when there is nothing to check — show it
      only with a file read, and then show the counts (days off, shifts).
    - a row that has one root mistake must not also list follow-on problems (the duplicated staff
      number row also showed a clock-number and a "more than one match" line).
W7. **Welcome card**: "14 questions · … · 14 can wait" reads as if all can wait. Use
    "N questions · plus M that can wait".
W8. **390 px**: in the problems box the heading takes its own column and squeezes the list. Stack
    heading above the list on narrow screens.
W9. Column matching list: keep the file's own column order, not alphabetical.
