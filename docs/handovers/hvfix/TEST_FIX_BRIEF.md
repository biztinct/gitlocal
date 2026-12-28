# HVFIX test-run fix round (branch `hvfix-all`)

You are a builder. Work only in this worktree. Do not commit, push, deploy, start
services or other agents. Rules of `HVFIX_COMMON.md` apply (white-label: the word "Odoo"
never in anything a user can see or hear; bump the manifest version of each module whose
product code or data you change; no home-directory paths or passwords in files).

The orchestrator ran the module test suites on a practice database before and after the
fixes. Four tests fail only after the fixes. Fix each so it passes on a real database.

## T1, T2 · Two new tests cannot patch `request`
`pb_ask_hr/tests/test_ask_hr.py::TestAskHrModel.test_employee_topic_words_use_the_page_language` (line ~73)
and `pb_me_portal/tests/test_me_home.py::TestMeHome.test_only_standard_gross_label_is_translated` (line ~284)
use `with patch.object(portal, 'request') as req:`. On a real run this raises
`RuntimeError: object is not bound` from `werkzeug/local.py` inside `unittest.mock`
(`_is_async_obj` touches the unbound proxy). Pass an explicit replacement
(`patch.object(portal, 'request', new=...)`, a `MagicMock`/`SimpleNamespace` built
beforehand) or use the repository's usual helper for a fake request (look at how other
tests in these modules do it, e.g. `MockRequest` from `odoo.addons.website.tools` or
`HttpCase`). Search the whole fix diff (`git diff d8a3e3fd2 -- '*/tests/*.py'`) for every
other `patch.object(<module>, 'request')` without `new=` and fix them all the same way.

## T3 · Stale version assertion
`pb_me_portal/tests/test_me_home_cards.py::TestMeHomeCards.test_06_font` (line ~449)
asserts the manifest version equals `19.0.3.12.3`; the manifest is now higher. Make the
test follow the house pattern for such checks (look at how sibling tests avoid breaking on
every bump) or update it to the current version. Search the changed modules for other
exact-version assertions that the bumps of this programme broke.

## T4 · The Payroll menu entry is still not open to Payroll Officer (product fault)
`pb_payhub/tests/test_payhub.py::TestPayHubStatic.test_the_hub_has_no_menu_and_exactly_one_rail_item`
(line ~211) fails after a real upgrade: `res.groups(78,) not found in res.groups(74,)` —
the record the test reads has only the old group, not
`pb_hr_payroll_base.group_payroll_base_officer`. So fix C1's menu/rail change did not
reach the database on upgrade (probably a `noupdate` record, a record owned by another
module, or groups written with a command that does not add). Find why, make the upgrade
apply it on an existing database (a targeted, repeat-safe post-migration if the record is
`noupdate`), and keep fresh installs right. Say in the report which record, why it was
skipped, and how to confirm on a database.

## Report
`docs/handovers/hvfix/TEST_FIX_REPORT.md`: what changed per item and what the
orchestrator must run.
