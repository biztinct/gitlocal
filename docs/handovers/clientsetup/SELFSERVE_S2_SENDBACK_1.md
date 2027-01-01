# SELFSERVE S2 — send-back 1 (tasks 1 and 2)

Independent review of the first delivery: no must-fix. Fix the items below, each with a test that
fails without the fix. Do not widen the scope. Report under "Send-back 1" in
`SELFSERVE_S2_REPORT.md`.

## Fix

F1. **Undo and re-read skip answers hidden by a question set** (`start_fill.py` around 284,
`start_pack.py` around 282 and 315). `withdraw_answers` covers every answer; the refill covers
only `_assigned_questions` (visible questions). With one-press sets this is easy to reach.
- Undo case: People files A and B are confirmed; the administrator switches off Shifts and
  attendance (or applies a set without it); Undo of B. The untouched WF-08 and OP-15 answers are
  deleted, not restored from A, and not listed as skipped. That breaks "Their answers are kept".
- Re-read case: a pending file is still fine after an Undo, but its hidden WF-08 answer is not
  refilled and keeps ids of removed departments; they come back when the topic is switched on.
- Fix: when restoring or refreshing, select the questions by bank key, including left-out
  questions and switched-off topics. One test for each case.

F2. **An unchecked filled answer that got a note or a later edit keeps dead ids**
(`start_fill.py` around 200-206): it is still `_start_unchecked()` but no longer
`_start_unchanged()`, so with `unchecked_only=True` it is neither withdrawn nor flagged. Keep the
person's edit, but remove the ids of records that no longer exist (or set the fill warning) so a
removed department can never be applied. Confirm with a test (contact adds a note to the filled
WF-08 answer without confirming it; Undo turns the pending file to "problems").

F3. **Freeze the old-format Undo test** (`test_start_pack.py` around 1240): the `after` marks are
built with today's `start_changes._mark`, so a change of the hash or of the ignored fields would
pass the test while real 19.0.19.2.0 logs stop undoing. Copy the released mark rule into the test
as literal code, and make the log realistic: at least one employee, one `came_with` row, a
non-empty `files` and `work`.

F4. **Set names and later releases** (`question_sets.py`): `unique(name_key)` over all sets means
a later release that ships a built-in set with a name a customer already used fails the upgrade
on every database. Make the database uniqueness cover custom sets only; keep the on-screen rule
that a custom name may not equal any existing set's name (ignoring case and spaces).

F5. **"Custom mix" must compare what the client would see.** A question left out inside a
switched-off topic must not turn the page to "Custom mix". Compare the optional topics that are on
and the left-out questions inside topics that are on.

F6. **One way of counting.** The set buttons count every visible question; the side panel says
"About 103 questions · 47 can wait". Use the side panel's counter for the set buttons too, in the
same words ("9 topics · about 103 questions").

F7. **Screen details.** After a failed save or rename (for example a name already used) the form
stays open, the message shows next to the name box, and focus returns to the name box. "Rename"
and "Delete" carry an accessible name with the set's name ("Rename the set Orchid mix").

## Real test run (local copy, 1 Jan 2027)

Upgrade of `pb_client_setup` and `pb_tenants`: 0 errors; the migration renamed the two plans
(`starter` → Essential, `growth` → Professional, codes kept). `TestStartPack` + `TestStartFill`:
one error —

`TestStartPack.test_undo_reads_19_0_19_2_0_log_without_current_writer` (test_start_pack.py:1245):
`UserError: Notes or tasks added to other records: 1. Nothing was removed.` The fixture creates a
record that gets a note or activity, so Undo refuses. Fix it as part of F3.

`tests/test_plan.py` (classes `TestSetupPlan`, `TestClientWelcome`, `TestMenuAccess`): 18 tests,
**2 fail**, both because the applied set is not reported back:

- `TestSetupPlan.test_question_sets_project_the_actual_client_questions`, line 43:
  `self.assertEqual(result['set_id'], item.id)` → `AssertionError: False != 1`
- `TestSetupPlan.test_custom_mix_and_shared_set_names`, line 77:
  `self.assertEqual(mixed['set_id'], essential.id)` → `AssertionError: False != 1`

Find out whether `set_id` is not stored by `apply_set`, is cleared by something that runs after
it, or is not returned by `read_plan`; fix the code if the code is wrong, the test only if the
test is wrong, and say which in the report.

`pb_tenants`: 478 tests, 3 fail (`TestAlerts.test_t8_a_full_machine_refuses_the_next_customer`,
`TestAlerts.test_t8_the_capacity_reading_is_real`,
`TestTenantAdminRailGuards.test_the_recovery_account_is_kept_and_cannot_be_logged_into`). The same
three fail on the unchanged released code on this local copy: not yours, leave them.

## Tests to add (no code fault known)

T1. Hiding answers by switching off a whole topic through a set (today only `omitted_ids` is
tested): the prompt counts them, the answers are kept and come back.
T2. An archived set that is still the applied set of a plan: the page loads and says "Custom mix".
T3. A viewer opening the Plan page when no plan exists yet.

## Kept as it is (no action)

- The "answered questions will be hidden" prompt counts only answers the client has checked
  (ledger SS-L10). File-filled answers nobody checked and drafts are hidden without a prompt;
  they are kept too.
- "Custom mix" shows after a release changes a built-in set. Accepted.
- When a client deletes our template's heading row, raw keys can still show on the matching
  screen. Older behaviour, out of scope.
