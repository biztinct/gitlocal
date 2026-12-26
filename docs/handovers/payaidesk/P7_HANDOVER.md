# PAYAI DESK P7 — explain employees and contracts (build brief)

Read first: `CHANGE_D7.md`, the S1–S8 security rules in `P2_HANDOVER.md`, `PAYAIDESK_LEDGER.md` (traps), then
`pb_payai_desk/desk/registry.py` and `checks_approvals.py` (copy their style). Work only in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/payaidesk` (branch `payai-desk`). Base: origin/19.1 `16d67b1d4`.

## Goal
On an employee or a contract, back-office staff switch PayAI Desk on, point at the record and ask why. PayAI gives a
true reason proved by that record, or offers a ticket. Everything the Desk does for approvals and leave is unchanged.

## Owner decisions
- D7–D10 stand: a cause that needs a set-up change is a `setup` verdict: one soft sentence, fix only in the support note.
- **D11 (26 Dec 2026):** an everyday detail missing on the person's own record (bank account, pay scheme, contract,
  manager, sign-in, working hours) is NAMED on screen ("This person has no bank account saved."). It is an `info`
  verdict. It NEVER says how or where to fix it. Real settings and access rights stay `setup`. The approvals pack
  keeps its present wording; do not loosen it.
- Easy English, short sentences, for a reader new to payroll. English and Vietnamese for every string.
- White label: the word "Odoo" never appears in anything a user can see or receive (labels, errors, tickets, .po
  msgstr). Technical identifiers and comments are exempt. No customer names anywhere, including tests.
- Lucide icons, no gradients, contrast 4.5:1, no hard-coded tenant.

## Facts (verified by reading; do not work them out again)
- Contract = `hr.contract` (`hr_contract/models/hr_contract.py`), not `hr.version`. States draft/open/close/cancel.
- Overlap rule: `hr_contract.py:119-150` (the exact domain, including the draft + kanban `done` case).
- `update_state` closes a contract when `date_end` or `visa_expire` is today or earlier.
- Pay run people: `pb_payrun_wizard.py` `_eligible_employees`: same company; `open`, or `close` with an end date;
  dates overlap the period; then feed status, shortlist and scheme narrow it. `_no_contract_reason` has the reasons
  but uses sudo: copy the logic as an ordinary read, do not call it.
- Scheme: `hr.employee.pb_paid_by_id` (`pb_scheme_map`); `pb.scheme.map.resolve_many(ids, cycle, on_date=)`.
- Job change `pb.job.change`: `employee_id`, `contract_id`, `state`, `effective_date`, `block_note`. Its ACL lets ANY
  staff login read it. Contract money change `pb.contract.proposal`: `target_id` = the contract; also readable by any
  staff login. Others by `employee_id`: `pb.bank.change.request`, `pb.profile.change.request`,
  `pb.contract.extension`, `pb.pay.change`.
- Screen gates: contracts `pb.contracts._cd_may_read()` and `_cd_unmask_wage()` (`pb_contract_360.py:226-263`);
  employees `_vault_is_hr()` and `_vault_unmask_wage()` (`pb_employee_vault/models/pb_people_360.py`).
- The Desk's scanner looks only inside `.o_action_manager`; some drawers open in the overlay container outside it.
  Employee/contract drawers are z-index 1041 (scrim 1040), lifecycle/probation 1400; PayAI's host is 1040.

## Security rules for this pack (read line by line by the orchestrator)
- E1 S1–S8 apply. No `sudo()`, `with_user` or SQL in `desk/`.
- E2 Gate: `hr.employee` needs the employee screen's own rule AND `has_access('read')`; `hr.contract` needs
  `_cd_may_read()` AND `has_access('read')`. Plain read access alone is not enough. Company = the record's company.
- E3 Never put an amount of money, a bank account number, an ID/passport/tax/visa number, a home address, a health
  detail, a leaving reason or somebody's typed reason in a verdict, a fact, a card, a dot, an AI message or a log.
  "No pay amount is set" is said only when the wage unmask rule is true for the asker.
- E4 Pending changes: because any staff login can read two of those tables, read them only for a person who holds the
  HR manager, contract manager, pay manager or payroll manager role, AND never when the record is the asker's own
  employee record or contract. Say only the kind of change, its date and its state; no old or new values. Name who it
  waits for only through the approvals pack's own request gate (`_open_request`); if that says no, leave the name out.
- E5 A read that the asker's rights silently narrow must never become a false "nothing found". For each negative
  statement ("no contract", "no pay scheme", "no sign-in") prove by test, with an HR-only user, that the asker could
  have seen the thing. If they could not, the check returns nothing. Archived logins need `active_test=False`.
- E6 Optional modules: probe `env.get(model)` / `_fields`; do not add a hard dependency only to read one model. Add a
  dependency when a gate needs it.

## Server: new `pb_payai_desk/desk/checks_people.py`
Register both subjects (card: the person's name; facts line: job and team, or contract state and dates; no money).
Put every name in `ctx.person(...)`. Verdicts, only when the data proves them:

Employee
1. `no_contract` / `not_running` / `starts_later` / `ended` — "Why is this person missing from this month's pay run?"
   (info, problem). Use the current month and say so. Never claim to know about a run you did not read.
2. `no_scheme` — same subject, no pay scheme covers them (info, problem). One question per cause must stay distinct,
   because a pressed question names its own finding.
3. `no_bank` — "Why can this person not be paid by bank?" (info, problem). If a bank change is waiting (E4), say that.
4. `no_login` / `login_off` — "Why can this person not sign in?" (info, problem).
5. `no_manager` — "Who approves for this person?" (info, problem).
6. `change_waiting` — a change is waiting for approval; `change_scheduled` — approved and starts on a date (info).
7. `change_failed` — job change with `block_note`: `setup`; the note's text goes to the support note only.
8. `left` — archived employee: "Why is this person not in the list?" (info; no leaving reason).

Contract
1. `draft` / `starts_later` / `ended` / `cancelled` — "Why is this contract not running?" (info).
2. `overlap` — "Why can this contract not start?" Another contract of the same person covers the same dates, with its
   dates (info, problem). Same domain as the rule above, also for a plain draft that would clash once started.
3. `dates_wrong` — not reachable on a saved record; leave it out.
4. `ending_soon` — ends within 30 days (info).
5. `change_waiting` (info), `change_failed` (setup).
6. `cannot_edit` — the asker may read but `_cd_may_write()` is false: `setup`, soft sentence; the role goes to support.
7. `missing_details` — no working hours, no pay category, no pay amount (E3) or no way to calculate pay (no pay scheme
   and no salary structure): name the missing ones (info, problem).

Order problems by what a person asks first: at most three questions are shown. Nothing wrong found → no invented
"all good"; the existing `other` path answers.
Dots (batch reads, max 80 ids, no query per row): employee = no contract running this month, or a failed change;
contract = overlap, or a failed change. Nothing else.

## Screens
- Put `data-desk-model` / `data-desk-id` on: People cards and table rows; employee page header; employee drawer header;
  Contracts cards and rows; contract page header; contract drawer header; Contract lifecycle rows and drawer header
  (contract id); Probation rows and drawer header (employee id). NOT onboarding, joining or journeys: their ids are not
  employees. Confirm the id by reading the server payload before you bind it.
- A page or drawer gets ONE button in its header, never over its close button or other actions.
- Widen the scanner so drawers in the overlay container are seen, without watching the whole page body.
- With a drawer open, the PayAI drawer and its cards must be visible, clickable and closable above it, and Escape must
  close the top layer only. Without the Desk on, nothing about stacking changes.
- Desk wording that says "row" must also be true for a page and a drawer.
- The picture taken for the ticket shows the drawer when the button was pressed in a drawer.

## Lesson
`docs/tutorial_poc/author/data.js`, key `askdesk`: add employees and contracts as examples, EN + VI, and their screens;
then `python3 docs/tutorial_poc/author/tools/gen_learn_data.py` and `--check`. Never edit the generated JSON by hand.

## Numbered checks (report each with its result)
1. Python tests for every verdict above: present when true, absent when false.
2. Access tests: plain staff, line manager and another company's HR get `no_access` and zero facts for a guessed id;
   HR without the payroll manager role never receives anything about pay amounts; E4 own-record and role rules; E5.
3. Scan every rpc return and the AI message for the fixture's wage, account number, ID number, typed reason and
   `block_note`: none present. `setup` returns contain no string of the support note.
4. Update `test_desk_security.py:146-151` (it expects `hr.employee` unknown and exactly two subjects) with another
   unregistered model; do not weaken it.
5. All existing Desk tests and node suites (`pb_payai_desk/tests/js`, `pb_learn` library) still pass.
6. A spot call for 80 employees uses a fixed number of queries (assert it).
7. Upgrade of every touched module on a local copy: zero errors. Vietnamese .po parses; no English left in Vietnamese.

Local database recipe: ledger T5 and `docs/handovers/mobileapp/MOBILEAPP_P1_CHECK.md`. Name your copy `pdesk_p7`; use a
free port on 127.0.0.1; jobs and mail off. Leave the copy in place for the browser walk and give its name in the report.
Split slow test runs; do not start more than two servers at once.

## Limits
Do not commit, push, deploy, touch any server, or start other agents. No version bumps. Do not touch approval or leave
check wording, `hr_contract`, or any payroll calculation. No migrations, no data changes.
Write the full report to `docs/handovers/payaidesk/P7_REPORT.md` and reply in 300 words or fewer: what changed, what
was run with results, anything open, and any place where the product differs from this brief.
