# SELFSERVE S2 — send-back 5 (verification of send-backs 1 and 2, and the real test run)

A second reviewer checked every item of send-backs 1 and 2 against the code. Fixed: F1, F3–F7,
T1–T3, the `set_id` tests (the tests were wrong, the code stores and returns the set), the Undo
test, M1, M2, M3, S2–S5, S7, the moved answers, translations. Still open:

## Fix

V1. **The answers page is still over budget (M4).** The per-request cache is safe (a plain
dictionary per page render). What still repeats:
- Approval paths, about 3 queries each: `_route()` uses `filtered()`, which drops the shared
  prefetch, so each path reads its workflow, version list and version separately (about 165 for
  55 paths). Load workflows and versions once for all bindings.
- Leave columns: `_columns()` is not cached; for unit, pay and allowance it calls `_options()`
  (seven country searches plus the home-country reads, 9–12 queries), at least eight times; and
  `LeaveAllowance._locks` (`leave_packs.py` around 913) repeats it for every uncounted or hourly
  kind; `lines()` rebuilds the home-country filter for each pack. Cache `_columns` and the
  home-country filter through the per-request reader.
- "Keep all" on about 57 paths recalculates each path without the cache (`_keep_usual`).
- The test `test_usual_page_query_budget` must clear the record cache first and measure a real
  page load (`GET /client-setup/answers?question=N`), not only `_usual_choices`. Budget: the usual
  choices add at most 150 queries on a company with ten kinds of leave and every approval path in
  the plan. (Its current state in the real run is in the results below.)

V2. **Endless send-back in analyst mode** (`models/usual.py` around 84, `models/answers.py`
56-62). Our analyst keeps a path, the path changes, the administrator presses "Send back"; the
question goes to the main contact, who gets no usual choice in analyst mode; if the contact picks
"Keep what is set now" the value is unchanged, the old frozen version stays, and the review says
"Changed since this answer" for ever. Fix: in `_post_approval_page`, when a `keep` is confirmed
on an answer with a frozen route and no offer, refresh the frozen text and version from the
pack's current route.

V3. **The plain sentences vanish after the press** (`models/usual.py` around 124-129). They
replace only the card text; once kept, OP-03 reads "Meeting minutes: 1440, … Repeat interval:
Once" in the client's answers, the review and the document, and PY-11 and LE-11 return to labels.
Use the same sentence wherever the answer's text is shown while the "usual choice kept" mark is
set.

V4. **F2, the rest of it.** The dead-id warning is set only when the pending file turns to
"problems". If the file stays "read", an unchecked answer that carries a note is skipped and gets
no warning although a department it names was removed. Flag it in that case too.

V5. **Small things**
- AT-05 lets a pay run start without every approval: add it to the list of answers that are never
  inside "Keep all".
- A database error in one usual-choice reader must not stop the remaining usual choices on the
  page (isolate each reader without a savepoint per question: catch, roll back to one savepoint
  taken only when a reader fails, or read in a way that cannot poison the cursor; say which).
- `test_current_snapshot_match_then_admin_apply` now uses WF-30, which needs an optional field:
  make it run on every base or add a second test that always runs.
- One wording per idea in the translations: Vietnamese uses both "thông thường" and "thường
  dùng", Indonesian both "biasa" and "umum", for "usual choice". Pick one each.

## Real test run (local copy, snapshot of the delivery after send-backs 1–3)

`TestClientApply`, `TestUsualChoices`, `TestLeavePacks`, `TestSetupPlan`, `TestClientWelcome`,
`TestMenuAccess`, `TestStartPack`, `TestStartFill`: 200 tests, **195 pass**, 1 fails, 4 error.
Upgrade of both modules: 0 errors. For each, decide whether the code or the test is wrong, fix
it, and say which.

1. `TestClientApply.test_confirmed_edit_invalidates_the_previous_page` (test_client_apply.py:362)
   — expected "This answer changed. Read it again.", got "Check and confirm this answer before
   applying it."
2. `TestLeavePacks.test_usual_only_includes_editable_cells` and
3. `TestLeavePacks.test_usual_page_query_budget` — both stop in the fixture:
   `models/plan.py:241 _check_people` → `ValidationError: Choose a member of staff who can work
   in this company.` (the query budget was therefore not measured).
4. `TestUsualChoices.test_private_declaration_for_contact_then_admin_apply` —
   `AccessError: You are not allowed to access 'Written requirement' (pb.cs.line) records. No
   group currently allows this operation.`
5. `TestUsualChoices.test_retry_note_stale_and_file_fill` —
   `psycopg2.errors.NotNullViolation: null value in column "state" of relation "pb_cs_upload"`
   (the fixture creates a People upload without a state).

The full suite (every other Client set-up test and the browser tests) runs after this round.
