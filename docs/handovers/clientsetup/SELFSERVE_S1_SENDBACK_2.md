# S1 Task 2 — corrections, round 1 (from the independent check and the orchestrator)

Verified as sound, do not rework: routes and the fence, the single public method, access rules,
company scope of the create path, file limits, escaping, translations.

A separate file `SELFSERVE_S1_TESTRUN_2.md` (same folder) holds the real test output from the
orchestrator's database run, when there are failures. Fix those too.

## Must fix

1. **Replacing a People or Calendar file fails** (`models/start_pack.py`, the `previous.write(...)`
   then `files.create(...)`, against the `_one_current` index). The write is deferred, the INSERT is
   not. Flush the old row first — same trap and cure as `models/answers.py:985-987`. Tests 07 and 08
   must pass on a database.
2. **Staff numbers.** `barcode` accepts only letters and digits, at most 18 (standard
   `_verify_barcode`). Clients write "EMP-001", "VN/0042". Orchestrator's decision:
   - keep the staff number exactly as written in `hr.employee.employee_id` (free text);
   - `barcode` = the letters and digits of it (for "EMP-001": "EMP001") when that is 1–18 long, not
     used twice in the file and free in the database; otherwise `barcode` stays empty and the
     preview says so in one quiet note with the count (not a blocking problem);
   - match an existing person on the staff number as written against `employee_id`, then `barcode`
     (as written, then letters-and-digits form), then `pb_source_ref`, all inside the company;
   - two rows whose letters-and-digits forms collide ("SP-001" and "SP001") are a row problem.
   Tests must use numbers with a hyphen and prove create, re-upload match and Undo.
3. **Our template with a column deleted or added** turns the example row into a person
   (`models/start_files.py`, template recognition needs exactly all 16 keys). Recognise the template
   when the key row holds ANY of our keys (unknown extra cells ignored, extra columns "Not used");
   never import the key row or the example row. Missing must-fill columns are one clear problem
   ("Your file has no Department column"), not row errors on hidden rows.
4. **"Remove" on a department with staffed sub-departments** (`start_people.py` `_summary`,
   `start_changes.py` removal loop). A department that has people, or has any active
   sub-department that stays, is never offered for removal and is refused at apply. Count people
   with `child_of`.
5. **Undo stops working after the nightly job** (`start_changes.py` `_mark` hashes the whole row;
   `pb_scheme_map`'s daily job writes `pb_paid_by_*` and `write_date` on every employee). Compare
   only meaningful columns: leave out `write_date`, `write_uid`, and stored computed / bookkeeping
   fields (derive the list from the field definitions: stored fields with a compute and no inverse
   are out; name any extra exclusions in one constant). Test: run
   `_pb_cron_recompute_paid_by()` after a confirm, then Undo succeeds; and a real change by a user
   (name, department) still blocks Undo.

## Should fix

6. **Clashes must show in the preview with their row**, not as "Check the names and staff numbers"
   at confirm: an archived job or cost centre code with the same name or code; a staff number (or
   its `barcode` form) held by an archived person or by another company (`barcode` is unique
   database-wide — say "This staff number is already used" without naming the other company); a
   clock number already in use or twice in the file. For an archived job or cost centre of this
   company: offer nothing clever, report the row and say "ask your administrator to restore it".
7. **Shared job levels** (no company) count as existing levels: match them, never duplicate
   (`JobLevels._level(..., shared=True)` is the model).
8. **The confirm screen must list changes to existing settings**, not only people: job → level
   changes, cost centre renames, team → cost centre changes, each with a count and the first five
   names, under "Will change". "No changes" only when nothing at all changes.
9. **Manager change must not move other approvers.** Where `expense_manager_id` (or any other field
   that recomputes from `parent_id`) exists, keep its value like `leave_manager_id`, and Undo
   restores it. Find such fields by reading the installed models, not by guessing.
10. **Undo refusals name what blocks them** with a count (brief 2.6): people with a contract, people
    or departments used by other records (say which kind: payslips, leave requests, timesheets,
    documents…), records changed since the upload.
11. **Staff in several companies.** The Start pack page and the confirm screen show the company
    name to a staff reader ("You are setting up: <company>"). The review block's links and Undo
    must act on the plan being reviewed: follow the same company resolution as the review screen
    that renders them, and add a test with a staff user whose default company differs.
12. **"Remove" ticks.** Stored default = nothing removed. The page shows the boxes ticked only the
    first time (no choice saved yet); after any save or refused confirm it shows the client's own
    choice. A direct call of `start_pack_action` without a saved choice archives nothing.
13. **Formula cells and long cells.** Do not refuse a whole file because one cell holds a formula:
    read the cached value (`data_only=True`); a formula with no cached value is a row problem for
    that cell. A cell over the length limit is a row problem for that cell.
14. **Text dates.** Real Excel dates and `YYYY-MM-DD` are accepted. Other text dates are accepted
    only when they can be read one way (a day above 12); otherwise a row problem: "Write this date
    as 2026-04-03".
15. **After go-live** the administrator's Start pack block stays visible, read-only (files, who
    confirmed, counts, download), without Undo.
16. Ambiguous existing names are reported on their real row, not row 1.

## Tests to add or strengthen

- check 4: a same-named department, job, level, cost centre and a person with the same staff
  number in ANOTHER company — none is matched or changed;
- check 5: a job-level change and a cost centre rename count as one changed record each;
- check 10: `changed_and_in_use` must assert the exact refusal, not "any error";
- check 11: template with deleted and added columns;
- check 12: anonymous request to every new route;
- two confirms of the same upload in a row: the second is refused cleanly, nothing doubles.

Keep the version at 19.0.19.1.0. Do not start Task 3. Do not commit, push, deploy or start other
agents. Append "Task 2 · round 1 corrections" to the report.

## From the real test run (see SELFSERVE_S1_TESTRUN_2.md)

17. 12 of 17 tests stop on `AttributeError: 'hr.contract.type' object has no attribute 'code'`.
    The test machine's base system has no `code` on `hr.contract.type`; the live server's base may
    have it. Never assume a field of a standard model: test `'code' in Model._fields` and fall back
    to the name. Apply the same care to every standard-model field the new code reads.
18. 2 tests stop on the badge rule (item 2 above). 1 test gets a 500 where it expects a 303, and 1
    compares a library record with an attachment: find and fix both causes.
