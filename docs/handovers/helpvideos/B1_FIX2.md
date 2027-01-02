# HELPVIDEOS batch 1 — fix round 2 (pay import journal: cut the rewrite back)

Worker brief. Stands alone. Do not commit, push or deploy; do not start other agents.
White-label rule: the word "Odoo" must never appear in anything an end user can see
(labels, errors, help, translations). Technical identifiers are untouched.

An independent review of fix round 1 (B1_FIX1.md, part A1) found that the rewrite of
`_get_payroll_journal` in `pb_hr_payroll_formula/models/payroll_import_batch.py` adds gates the
bug never needed and can break multi-company clients for whom loading pay data worked before.
This is the core pay path for every client: make the SMALLEST change.

## Do

1. **Restore the old body of `_get_payroll_journal`** (as at `git show 458065266:pb_hr_payroll_formula/models/payroll_import_batch.py`):
   return `self.payroll_journal_id` or the scheme's journal UNCHECKED (no `check_access('write')`,
   no `company in self.env.companies` gate, no company domain on a chosen journal, no sudo for a
   chosen journal — reading the id off the batch or scheme needs no journal access).
   Only in the fallback (nothing chosen): replace the direct `account.journal` search with the
   existing helper `_get_first_general_journal(self.company_id, for_batch_create=True)`; if that
   finds nothing and the user cannot read journals, raise a plain `UserError` (easy English, e.g.
   "No payroll journal is set for this company. Ask your payroll manager to choose one in the pay
   scheme."), otherwise keep the old create-a-default behaviour exactly.
   Callers must only use `.id` of the result.
2. **Keep** from round 1: the pay run created with `journal_id` from `_get_payroll_journal().id`;
   the payslip create that drops a `journal_id` context key; the `do_process` savepoint and the
   `block_reason` report in `pb_import_wizard`; `_pbf_base_domain(ignore_unassigned=...)`.
3. **Fail once, loudly, not per row.** In `action_process`, before `self.state = 'processing'`,
   when payslips will be created and `journal_id` is a field of `hr.payslip`, call
   `_get_payroll_journal()` once so a journal problem raises to the user instead of turning every
   row into an error with the batch ending "done" and no payslips. Do not change anything else
   about row processing.
4. **Guided import lock** (`pb_import_wizard/static/src/js/import_wizard.js`): when the server
   RETURNED an error (savepoint rolled back, batch is still validated) leave the user on the step
   to fix and press again, as before. Keep "Open batch / Start again" only for the thrown-request
   branch.
5. **Tests**: update `test_import_journal.py` so that (a) journal assertions do not silently skip:
   skip the test class explicitly with a message when the accounting extension is absent; (b) add:
   chosen journal belonging to another company is still used; a second user with only another
   company ticked can process the batch; a user with accounting rights behaves as before; the
   pre-check raises one clear error when no journal can be found by a payroll-only user.
6. Bump versions of touched modules. Run the offline tests you can. List what I must run on the
   practice database.

## Do not
- Touch generated Learn files by hand, recorder cases, seeds or the catalogue.
- Widen access: no sudo beyond the single fallback id lookup already in the helper.
