# S1 — final polishing batch (third independent check + second browser walk)

State: no must-fix faults remain. Every item of SENDBACK_3 and SENDBACK_4 was verified as fixed
(two partly: see F1, F6). The walk confirmed: Undo works straight after a confirm, Remove boxes
start unticked, "Confirmed earlier" line, clear totals, named managers, date wording, plurals,
390 px layout, no console errors, contrast passes. Do not rework what is verified.

This is the last batch for stage 1. Fix each item, add the test named, change nothing else.

## A. From the code check

F1. **Archived job with an active twin, when the file has a Job level column** (`start_fill.py`
    119-121 runs the jobs-and-levels cleaner at reading; `people_packs.py:16-20` and
    `JobLevels._lookup` search archived jobs). The client is stopped with "More than one entry
    matches Packer. Check it in Job structure." — a screen the client cannot open. The active job
    is used; a clash with company records that the client cannot fix skips that answer with one
    plain line (same rule as cost centres) and never blocks the file. Same for an existing job
    whose current level is archived. Test: `test_07_rehire_case_badge_and_active_job` with a
    level column.
F2. **Undo only the newest confirmed file.** Undo of an older confirmed file while a newer
    confirmed file exists is refused: "Remove the newer file first." After an Undo, if an earlier
    confirmed file still stands, its answers are filled again from it (only where no client work
    would be overwritten). Test: confirm A, confirm the same file as B, Undo A refused; Undo B
    then leaves A's answers true.
F3. **Undo must not delete what a person added to a created record by model-and-id links**:
    chatter messages written by a person (not system log lines from the confirm itself),
    scheduled activities, approval requests (`biz_approval_workflow` requests point by id). Any of
    these, added after the confirm, blocks Undo and is named with a count ("Notes or tasks added
    to these people: 2"). Test with a note and with an activity.
F4. **Example row when the key row was emptied or a blank row was inserted**
    (`start_files.py:288`): skip an untouched example when it is the first non-empty row after
    the heading row or key row, in the People sheet and both Calendar sheets. Test: key row cells
    cleared; blank row inserted above the example.
F5. **A client's own headings that equal our keys** (`start_files.py` 247-252): headings like
    `staff, name, department, email, job, Manager ID, Joining date` must not turn the last two
    into "Column F / Column G — Not used". When there is no separate heading row above a key row,
    show each cell's own text and match leftover headings by the usual word list. Test it.
F6. **A checked but unedited answer keeps its standing** (`answers.py` 188-205,
    `document.py:164`): pressing "Looks right" raises the revision, after which the answer no
    longer counts as unchanged. "Looks right" is not an edit. Consequences to make true, each
    with a test:
    - the requirements document and Configure still show it as set from the People file;
    - Undo withdraws it like any unchanged fill (the walk: "Who reports to whom", checked with
      "Looks right", stayed "Answered" with removed people);
    - a corrected file still refreshes it (D1) — and it then becomes "Filled, please check" again.
N1. A text date like `05/05/2026` can only mean one day: accept it.
N2. The note "The records from this file were removed. Check this answer." names the file, and
    clears when the client saves or checks the answer again, or when a later file is confirmed.
N3. An administrator is never told to "Check these records with your administrator". Say what
    blocks and what to do ("This file was confirmed before removal was possible. Remove its
    records by hand in People and Departments.").
N4. Public-holiday timesheet lines the system writes later for created people (a holiday added
    after the confirm) do not block Undo: they are system-made (holiday link set, unchanged) and
    go with the person. A timesheet line a person entered still blocks.

## B. From the browser walk

B1. **Configure must say when a filled answer is unchecked.** The holidays answer filled from the
    Calendar file showed only "Draft · needs your check". For every filled, unchecked answer
    (plain or guided) the administrator sees the existing sentence with the file named:
    "From the client's Calendar file — the client has not checked this."
B2. **The unconfirmed file's counts go stale after an Undo or a confirm of another file** (the
    pending file still said "New people 2 · People to update 1" after the records were removed).
    Re-read the current unconfirmed People file after every Undo and confirm, so the page always
    shows what pressing confirm would do.
B3. **After the client edits a filled answer, the page does not update**: "Looks right" stays and
    the topic count is old until a reload. Update the line, the buttons, the list status and the
    count in place after the save (or reload the page section).
B4. **After Undo the administrator sees no result.** Show what was removed ("Removed: 6 people, 5
    departments, 5 jobs…") and keep, on the file's row, who removed it and when.
B5. Wording and layout, easy English:
    - file states: "Read" → "Ready to confirm"; "Needs attention" → "Needs fixing"; "Kept" →
      "Saved"; a file replaced by a newer upload shows "Replaced", not "Removed";
    - dates and times without seconds, month by name ("1 Jan 2027, 7:06 pm"), through the
      framework's formatter in the reader's language;
    - one section, not two headings, for people and departments that are already here and not
      in the file: the count line, then (only when there are empty departments) "Empty
      departments you may no longer use" with a box per department name and "Tick a department
      only if you no longer use it. It is hidden, not deleted.";
    - the "already here" names: show the count and at most 20 names, then "and N more";
    - "Your heading → our detail": add "* must be filled" under the list;
    - the Calendar card gets the same kind of one-line explanation as the other cards ("Public
      holidays are filled in for your country. Add your closure days and your shifts.");
    - answers created at confirm read "From your People file · set when you confirmed the file"
      (not "· checked", which nobody pressed);
    - "Looks right" and "Start empty instead" sit together next to the status line at the top on
      every kind of answer, including the long guided ones.
B6. Test gap: `test_10_confirm_time_dependents_and_later_work` inserts its dependent line by
    patching `finish`; add a second test that lets the real create path write the holiday
    timesheet lines when that model is installed (skip with a clear message otherwise).

Every new or changed user-visible string needs vi_VN and id_ID entries. Run every `check_*.py`
in this folder. Keep the version at 19.0.19.2.0. Do not commit, push, deploy or start other
agents. Append "Final batch" to the report and stop.
