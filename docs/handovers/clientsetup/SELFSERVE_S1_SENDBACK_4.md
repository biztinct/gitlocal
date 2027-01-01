# S1 Task 3 — corrections, round 1 (independent check + real test run)

Real run: upgrade clean, 44 of 45 tests pass. Verified sound, do not rework: no path overwrites a
client's own, checked, edited, delegated or decided answer; the mark is the existing one; scope;
value shapes through the real cleaners; one savepoint at confirm; wording and translations.
Your finding SS8 is right (the shifts question is a guided pack); the facts file will be corrected
by the orchestrator.

## Must fix

M1. **Answer size must never block or roll back the people confirm** (`models/start_fill.py`
    73-80, 116-136; plain cleaner limit of 600 rows in `models/question_editor.py:113-115`). A
    700-person file reads clean, then confirm fails on the 601st row of "who reports to whom" or
    "clock numbers" with "Check the answer and try again." Rule: when the rows do not fit, keep as
    many as fit and make the last row a plain count ("…and 101 more people in your People file")
    if the cleaner accepts that; if the shape cannot carry it, skip that one answer and show one
    plain line on the Start pack page ("Too long to show as an answer. It stays in your People
    file."). Records are still created. Test with 700 managed people and clock numbers.
M2. **Analyst mode** (`models/answers.py` 395-396, 435-436; `start_fill.py` 97-98):
    - the analyst can press "Looks right", confirm a guided filled answer, and "Start empty
      instead"; in analyst mode the analyst's check counts as the check;
    - a confirm by the main contact (or anyone allowed) in analyst mode still writes the six
      created answers. Test both.
M3. **Undo must take back the answers it filled** (`models/start_pack.py` 262-264;
    `start_fill.py:113`). After Undo the client still sees "From your People file · checked", one
    answer holds deleted department ids, another could be applied and recreate the removed jobs,
    and a corrected file cannot replace them. Rule: Undo withdraws every answer that came from
    that upload and is unchanged since the fill (same value, revision, files and notes, no
    decision). An answer the client changed stays, loses the "created" status and shows
    "The records from this file were removed. Check this answer." Test: confirm → Undo → corrected
    file → confirm gives the corrected answers.

## Should fix

S1. **A filled value whose source is gone is emptied** (`start_fill.py:101`): after a column is set
    to "Not used", or a newer file has no such column, an unchecked and unchanged filled answer is
    removed, not left saying "From your People file".
S2. **Cost centre rules are found at reading, not at confirm** (`models/people_packs.py` 387-411):
    run the same cleaner when the file is read and report its refusals with the row. A clash with
    something already in the company that the client cannot fix never blocks the confirm: skip
    that answer with one plain line.
S3. **"Created by the start pack" must notice later client changes** (`models/review.py` 500-504):
    compare revision and files as well as the value (the employee-list answer's value is always
    empty). A corrected attached list or a client note shows as a change to review.
S4. **Requirements document** (`models/document.py` 121-155): the six created answers show as set
    ("Set from your People file"), not as to-do or "We can do this".
S5. `docs/handovers/clientsetup/check_released_answers.py` now fails 2 of 21
    (`'Answer' object has no attribute '_start_unchecked'`, from `answers.py:133`). It passed
    before Task 3. Fix the stand-in object or the call so it passes again, and run every
    `check_*.py` in that folder before you report.
S6. **Late-rule groups**: not one row per person. Use the smallest true form the pack accepts:
    whole departments when everyone in a department has the same group, names only for the
    exceptions. Over the pack's limits → skip with one plain line (as M1).
S7. **One contact reads, another confirms**: at confirm, also create the missing unchecked answers
    (default workplace, contract types, late-rule groups) for questions in the plan.
S8. `fill_upload_id`: use `ondelete='set null'` so deleting a plan or an upload is never blocked.
S9. Test fixture: `TestStartFill.test_http_labels_checks_and_start_empty` fails with
    `AccessDenied` from `models/access.py:22` (`_check_credentials`): the test's client user is not
    a real portal (share) user. Create it the way `tests/test_guided_client.py` creates its client.

## Decisions (final)

D1. **A corrected People file, confirmed later, refreshes the created answers** that are unchanged
    since they were filled (this extends brief 3.2 and 3.5). Edited ones stay.
D2. **"Who reports to whom and who handles HR"**: the file has no HR-contact column, so this
    answer is created as "Filled, please check" (not checked), with the HR cell empty. Show the
    country by name, not "VN".
D3. **A filled answer that is not checked is not "answered"**: it does not count in a topic's
    "x of y answered", and it counts in "Need your answer" on the Start pack page. Its status in
    the list stays "Filled, please check".

## Tests to add

- an answer typed before any upload, for each of the five reading questions, survives a fill;
- a delegated answer, an answer with a decision, a note or a file: each guard has a test that
  fails when the guard is removed;
- Undo, 700 rows, a removed column, one contact reads and another confirms, analyst mode;
- the "From your files" heading in the left list (the check dropped from
  `test_guided_client.py` must be replaced).

Keep the version at 19.0.19.2.0. Every new or changed user-visible string needs vi_VN and id_ID
entries. Do not commit, push, deploy or start other agents. Append "Task 3 · round 1 corrections"
to the report.
