# PAYAI DESK P7 — independent check (26 Dec 2026)

Checked: the uncommitted diff against `16d67b1d4` plus the untracked files. Nothing was fixed or committed.
**Verdict: FIX FIRST.** One blocker (a false answer on the ordinary way a change fails), seven should-fix.
No amount, account number, ID number, typed reason or block note reached anybody in any attack.

How it was tested: own database copy `pdesk_p7c` (from `pdesk_p7`, jobs off, 127.0.0.1:8691), and 17 temporary tests in
a throwaway module outside the repository, built on the builder's `PeopleCase` and on `pb_job_change`'s own fixtures.
Lines marked "Proof" are the printed results. The copy, its files and the temporary tests are deleted.

## Blocker

### B1. An approved change that could not be carried out is reported as "waiting for approval"
`pb_payai_desk/desk/checks_people.py:260-272` (`_waiting_changes`), `:314-331` (`_failed_changes`), `:457` (bank)
- The checks tell "failed" from "waiting" by `block_note` on the change. On the normal route that note never survives:
  `job_change.py:1084-1086` and `biz_approval_workflow/models/proposal.py:594` write it and then raise, inside the
  engine's savepoint (`engine.py:1645-1661`), which rolls it back. The reason is kept on the REQUEST instead
  (`state='approved'`, `block_reason=…`). The change itself stays `pending` with an empty note.
- Reproduce: send a job change that starts today, change the person's wage meanwhile, approve every step.
- Proof: change `pending`, `block_note False`; request `approved`, "Nothing was changed: somebody else changed monthly
  pay since this was sent in…". The Desk said, for the employee and for the contract: "Yes. A change is waiting for
  approval. It does not count until it is approved." No `change_failed`, no dot, no support note.
- Why the tests are green: the fixture sets `state` by SQL and passes `block_note` in (`test_desk_people.py`, `change()`).
- `change_failed` does work for a scheduled change that fails on its start day, and for one sent back (both tried for real).
- By reading only, not run: contract, pay, bank, profile and extension changes go through the same engine savepoint. For a
  bank change the `no_bank` answer would also say "A bank account is waiting for approval".
- Done when: a real approval through the engine that fails to apply gives `change_failed` and never `change_waiting`.

## Should fix

### S1. "No contract runs this month" is false when the contract is with another company
`checks_people.py:652` (dot), `:413` (`ended`), `:409`, `:417`
- `_contracts` keeps only contracts with the employee's own company, but only the `no_contract` sentence names it.
- Reproduce: a person with a running contract moves to company B; the contract stays with company A.
- Proof: dot "No contract runs this month." With an older closed contract in B: "This person's last contract ended on
  Thu 26 Nov 2026. No contract runs in December 2026." An HR user of company B alone gets the same words and cannot see
  the running contract (E5).
- Done when: the dot and all four sentences name the company, or stay silent.

### S2. A person who IS in this month's pay run is told why they are missing
`checks_people.py:376-392`
- A pay run also takes people who work for a host company, without a contract there
  (`pb_payrun_wizard.py:373`, `:808-814`, confirmed `pb.work.segment`).
- Proof: `_eligible_employees` for the month contained the host record; the Desk said "This person has no contract with
  AW Beta. A pay run needs a contract that runs in December 2026." and showed a dot.
- Done when: a confirmed host stretch in the month silences the check and the dot.

### S3. A hidden later change makes an old failure look current (E5)
`checks_people.py:314-331`
- "The latest change of its kind" is read through the asker's own rules. The role pair HR officer + contract manager
  passes E4 but sees only job changes they prepared or were asked to decide (rule "Job change: HR and the pay team" does
  not include the HR officer role).
- Proof: an old returned change, then a later applied one by somebody else. That user saw 1 of 2 changes and got
  `change_failed` and the dot "A change could not be made."; the payroll manager correctly got nothing.

### S4. A system administrator can read the pending change on their own record through somebody else's case (E4)
`pb_payai_desk/models/payai_desk.py:226-228`
- `rpc_case` returns any case to `base.group_system`. The record gate is asked again; the E4 rules are not.
- Proof: asked directly, the administrator got nothing about their own record. With the case number of the HR lead's
  question about them: `ok: True`, "Yes. A change is waiting for approval. It does not count until it is approved."
- Case numbers count up, so they are easy to guess. The same role can also read `answer_json` on the model.
- "Administrators any" is the older P2 rule; P7 made it carry E4 content. Fix it, or have the owner accept it.

### S5. E4 "never about yourself" misses a second employment record of the same person
`checks_people.py:238-241`
- Only `employee.user_id` is compared. Second and host employments are joined by `pb_person_id` and often have no login.
- Proof: two records with the same `pb_person_id`, login on one only. The payroll manager asked about the other record of
  themselves and got `change_waiting`.

### S6. Without AI, any typed question gets the one problem there is
`pb_payai_desk/desk/answer.py:62-68` (unchanged code, new effect)
- When exactly one problem exists it is given as the answer to everything. That fitted an approval; an employee is a much
  wider subject. It applies with the AI off, for people without the PayAI role, over the limit, and on an AI error.
- Proof, for a person with no manager: "How many leave days are left?", "Why was the payslip wrong?" and "What is this
  address for?" each got the answer "This person has no manager saved."
- Done when: for these two subjects a typed question that matches nothing gives `other`.

### S7. "Month" stays English in Vietnamese
`checks_people.py:385`, `pb_payai_desk/i18n/vi_VN.po:958`
- The entry has only a `model:` reference, so text from code is not translated. It needs a `code:` reference.
- Proof: fact `{'label': 'Month', 'value': 'tháng 12 năm 2026'}` for a vi_VN reader. It shows on the pay run answer.
  A scan of all strings in the file found no other case. The report's "none in English" is wrong here.

## Polish
- P1. `checks_people.py:353`: a scheduled change that failed once is tried again by itself ("it will be tried again"), but
  the support note says to put it right and send it in again.
- P2. The ticket picture is now the whole drawer. In the contract drawer that includes "Monthly wage" for people who may see
  it (`contract_360.xml:231-237`). The picture travels with the ticket, which client roles with browse rights and support
  can open. The brief asks for this picture and the lesson warns about it; the owner should know.

## Checked and found right
- **E1**: no `sudo()`, `with_user` or SQL in `desk/`. **E2**: staff, line manager, the person, other company's HR: `no_access`.
- **E3/E4 by comparison**: every rpc answer for 8 questions plus card and dots, before and after 7 pending or failed
  changes, was byte for byte the same for the person themselves, an HR officer, a team-only HR user and plain staff. Wage 0
  against a set wage: the same for HR without the pay role.
- **AI message**: names, a typed account number and a typed wage left as marks. Company name in a question is not hidden (as before).
- **D7/D11**: `setup` returns the soft sentence only; info answers name the gap and no way to fix it.
- **Month edges**: ended on the last day of last month, on the 1st, today; starts on the last day and next month; closed with a
  future end. Each agreed with `_eligible_employees`. Archived manager, portal login and unreadable foreign login: no false "none".
- **Several pay schemes**: own scheme of the other kind of run is not called "none".
- **Screens, by reading**: ids bound to the right record on all eight templates; with the Desk off `data-desk-over` is never
  set, so the Escape guards do nothing; stop removes buttons, marks and the layer mark from both watched areas; the overlay
  container is watched for child changes only. The backend bundle builds with no style errors.
- "Odoo" is in no new user-visible string. English is easy and short. The other Vietnamese reads correctly.

## Tests as run
| What | Result |
|---|---|
| Upgrade of the seven modules on `pdesk_p7c` | 0 errors |
| `pb_payai_desk` Python | 131 run, 0 failed, 0 errors |
| `pb_learn` Python | 469 run, 13 failed, 2 errors; those 15, run again on the base code, fail with identical messages |
| Node: Desk | 161 of 161 |
| Node: eight `pb_learn` suites | 0 failed |
| `gen_learn_data.py --check` | up to date |

## Not tested
- No browser: stacking, Escape, focus, the picture, phone width and contrast rest on code, node tests and the builder's walk.
- A real AI model; the ticket sent end to end; the five other touched modules' own Python tests.
- B1 was run for real with a job change only.
- What the two new dependencies would install on each live site (report, difference 1).
