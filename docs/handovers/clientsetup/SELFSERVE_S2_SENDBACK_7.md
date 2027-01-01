# SELFSERVE S2 — send-back 7 (verification of send-back 5: small leftovers, and the full test run)

Verified as fixed: V1 (cache per render, shared reads, "Keep all", a real page-load test), V2,
V3, V5. Four of the five changed tests were rightly test faults. Left:

## Fix

W1. **The order of checks in the client door gives a wrong message** (the first of the five
tests: "the test was wrong" is not true). `_application_ready` (`client_apply.py` around 34-41)
also refuses answers already recorded as matching the site, and it runs before the revision
check, so a contact who has just confirmed an edit is told "Check and confirm this answer before
applying it." Order: `_confirmation_block` and the staff-edit check, then the revision ("This
answer changed. Read it again."), then the remaining conditions. Restore the original assertion
in `test_confirmed_edit_invalidates_the_previous_page`.

W2. **The dead-department warning is set but never shown** (`views/answers.xml` around 179 shows
a warning only when the source file's state is "removed"; in the V4 case the source is the
pending file, still "read" or "problems"; `_start_warning_text` would also name the wrong file).
Show a warning whenever the answer carries the fill warning, with words that name no file: "A
department in this answer was removed. Check this answer." Both translations.

W3. **Readers that still repeat per question** — a company with active time rules and a pay
scheme could pass the 150-query budget: WF-09, WF-10 and WF-11 each rebuild the full time rules
(`time_packs.py` 194-204, 12–15 queries each); PY-04 builds 12 months with a holiday search per
month; money limits look up the currency per path; the policy check runs once per kind of leave
with a policy category. Share each through the per-request reader. Extend the budget test's
company with active time rules and a pay scheme, or add a second budget test that has them.

W4. Call `self.env.flush_all()` before the usual-choice loop (`usual.py` around 157: the
savepoint uses `flush=False`; a write first flushed inside it would be lost if a reader then hit
a database error).

## Full test run (local copy, the delivery after send-backs 4 and 5)

Run on the delivery after send-backs 4 and 5 (before send-back 6); 318 tests so far, still
running. Nine fail or error, in two groups — both look like test faults, but check:

- `TestApprovalRoute.test_keep_all_paths` (ERROR)
  File "pb_client_setup/models/plan.py", line 280, in _check_people
  `odoo.exceptions.ValidationError: Choose a member of staff who can work in this company.`
- `TestApprovalRoute.test_missing_route_can_take_a_manager_proposal_without_publishing` (ERROR)
  File "pb_client_setup/models/plan.py", line 280, in _check_people
  `odoo.exceptions.ValidationError: Choose a member of staff who can work in this company.`
- `TestApprovalRoute.test_untouched_manager_proposal_keeps_the_mark_and_checks_the_offer` (ERROR)
  File "pb_client_setup/models/plan.py", line 280, in _check_people
  `odoo.exceptions.ValidationError: Choose a member of staff who can work in this company.`
- `TestApprovalRoute.test_usual_route_is_the_published_version_not_a_moving_default` (ERROR)
  File "pb_client_setup/models/plan.py", line 280, in _check_people
  `odoo.exceptions.ValidationError: Choose a member of staff who can work in this company.`
- `TestClientApply.test_direct_writes_and_forged_defaults` (FAIL)
  File "pb_client_setup/tests/test_client_apply.py", line 83, in refused
  `AssertionError: expected_regex must not be empty.`
- `TestClientApply.test_failure_after_real_write_rolls_everything_back` (FAIL)
  File "pb_client_setup/tests/test_client_apply.py", line 83, in refused
  `AssertionError: expected_regex must not be empty.`
- `TestClientApply.test_forged_flags_do_not_bypass_either_guard` (FAIL)
  File "pb_client_setup/tests/test_client_apply.py", line 83, in refused
  `AssertionError: expected_regex must not be empty.`
- `TestClientApply.test_modes_admin_only_and_history` (FAIL)
  File "pb_client_setup/tests/test_client_apply.py", line 83, in refused
  `AssertionError: expected_regex must not be empty.`
- `TestClientApply.test_only_main_contact_before_answer_lookup` (FAIL)
  File "pb_client_setup/tests/test_client_apply.py", line 83, in refused
  `AssertionError: expected_regex must not be empty.`

Group 1 (`_check_people`): the fixture's analyst or contact is not a member of the company —
the same fault you fixed in the leave tests. Group 2 (`refused` helper, line 83):
`assertRaisesRegex` is called with an empty pattern; the helper must require a message.

**Measured page speed** in this run on the local demo company (real `GET
/client-setup/answers` requests in the page tests): median 281 queries, highest 1,561. Before
stage 2 the same pages took about 75. So W3 is real: bring the highest under 75 + 150.
