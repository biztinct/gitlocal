# S1 — closing fixes (fourth independent check of the final batch)

All 16 items of the final batch were verified as fixed. Two of them introduced a way for Undo to
be refused for good. The cure is to SIMPLIFY, not to add more tracking. Change only what is listed.

## 1. Holiday timesheet lines: stop tracking them one by one (M1, S1, S4)

Fault: the confirm now writes public-holiday timesheet lines for the new people and records each
line's id and mark as "came with this file". The base module deletes and re-creates those lines
whenever a holiday's dates are written (and our Holidays screen writes the dates on every save,
even a rename), so the recorded ids vanish and Undo says "The records no longer match this file"
for ever.

New rule — holiday-linked timesheet lines are system-owned and are never evidence of anything:
- a timesheet line with its holiday link set (`global_leave_id`) that belongs to a person created
  by the file is NOT recorded in `created`, has no mark, is never compared, and never blocks Undo,
  whenever it was written;
- at Undo, all holiday-linked lines of the created people are removed first (clearing the link the
  way the base module requires), then the people;
- a timesheet line WITHOUT a holiday link on a created person still blocks Undo, as today;
- delete `_later_holiday_lines` and the value-by-value comparison with the generator: they are no
  longer needed;
- keep the generator call at confirm so these people get the same holiday lines as people added
  one by one, but run it in its own savepoint: any exception (a changed signature on another
  build, a validation error from timesheets) is logged with the upload id and the confirm
  continues. Never show "Check the names and staff numbers" because of it.
Tests: confirm → rename a future holiday → Undo works; confirm → move it → Undo works; confirm →
remove it → Undo works; confirm → a person enters an ordinary timesheet line for a created person
→ Undo is refused and names timesheets; the generator raising `TypeError` does not stop a confirm.

## 2. Nothing after the removal may cancel an Undo or a confirm (M2, S2, N-2)

Fault: after Undo of file B the answers are filled again from the earlier file A, and the pending
file is re-read, both inside the Undo's savepoint. A department of file A that someone renamed
since makes the re-fill raise `KeyError`, which the general handler turns into "A record is still
in use. Nothing was removed." — every time.
- The re-fill from the earlier file and the re-read of the pending file each run in their OWN
  savepoint, after the Undo (or confirm) itself has succeeded. On any exception: roll back that
  savepoint only, log it with the upload id, keep the Undo. Database concurrency errors
  (`OperationalError`) are still re-raised.
- The re-fill skips any answer whose records can no longer be found by name (no `KeyError`):
  look records up with a safe lookup and leave that answer empty.
- After the re-read of a pending file, run its fill again for answers that are still unchecked and
  unchanged, so no answer keeps ids of records the Undo deleted.
Tests: confirm A → rename one of its departments → confirm corrected B → Undo B succeeds, and
A's other answers are back; a re-read that raises does not cancel the Undo.

## 3. A title row above a client's own headings (S3)

`start_files.py:250`: the row above counts as the heading row only when it matches most of the
columns (at least 60% of the non-empty cells of the candidate row match a known heading or key,
and at least three do). A two-cell title such as "ACME | Staff list 2026" is skipped. Test it.

## 4. One label (N-4)

After "Looks right" on an answer created at confirm, the line must read the same before and after
a reload: "From your People file · checked".

Every new or changed user-visible string needs vi_VN and id_ID entries. Run every `check_*.py`
in this folder. Keep the version at 19.0.19.2.0. Do not commit, push, deploy or start other
agents. Append "Closing fixes" to the report, listing every function you removed, and stop.
