# PAYAI DESK P7 report — ask about an employee or a contract

Built in the worktree only. Not committed, not pushed, no server touched, no version bumps, no migrations.
Fix rounds 1 and 2 are at the end. Where they changed something, the text above is corrected.

## What a person sees now
- With PayAI Desk on, the round button is on the cards of People, Contracts, Contract lifecycle and Probation, and once in
  the header of the employee page, the contract page, the employee drawer, the contract drawer and the two board drawers.
- Employee answers: left, contract not started / not running / ended / none this month, a change that did not go through, no
  pay scheme, no bank account, no sign-in or sign-in switched off, no manager, a change waiting, a job change that starts later.
- Contract answers: another contract on the same dates, a change that did not go through, missing details, draft / starts
  later / ended / cancelled, ends within 30 days, a change waiting, cannot be edited.
- With a drawer open, PayAI opens above it and stays usable. Escape closes PayAI first, then the drawer.

## Files
- New: `pb_payai_desk/desk/checks_people.py`, `static/src/js/desk_layers.js`, `tests/test_desk_people.py`.
- Changed in `pb_payai_desk`: `desk/__init__.py`, `__manifest__.py`, `i18n/vi_VN.po`, `desk_rows.js`, `desk_service.js`,
  `desk_coach.js`, `desk_words.js`, `desk_pictures.js`, `desk.scss`, `tests/__init__.py`, `test_desk_security.py`,
  `tests/js/desk.test.mjs`.
- Markers in the templates of `pb_people`, `pb_employee_vault`, `pb_contracts`, `pb_contract_lifecycle`, `pb_probation`.
- One Escape guard each in `employee_360.js` and `contract_360.js`. It does nothing unless PayAI is open above the drawer.
- Lesson: `docs/tutorial_poc/author/data.js` (`askdesk`), generated `learn_content.json`.

**Release list:** pb_payai_desk, pb_people, pb_employee_vault, pb_contracts, pb_contract_lifecycle, pb_probation, pb_learn.

## Numbered checks
1. **Verdicts, present and absent: pass.** 40 tests (29 employee, 11 contract).
2. **Access: pass.** 12 tests: `no_access` and no facts for a guessed id, nothing about pay amounts without the role, E4 role and
   own-record rules, E5 (a narrowed read is never "none").
3. **Leak scan: pass.** Wage, account number, ID number, typed reason and `block_note` are in no return and no AI message. A
   `setup` answer holds one soft sentence and nothing of the support note.
4. **Old security test updated: pass.** It now uses `hr.department` and `pb.job.change` as the unknown kinds of record.
5. **Existing suites: pass.** All other Desk classes: 77 tests, 0 failed, 1 error. The error was two servers writing to one
   database at the same moment; run again alone, that class passed. Node: Desk 161 of 161, eight `pb_learn` suites 0 failed.
6. **80 employees: pass.** The number of queries is the same for 1 and for 80.
7. **Upgrade of the seven modules: 0 errors.** Vietnamese file: 260 entries, none empty. "Month" was still English in the
   first round; it is fixed and a test now loads every text of the file.

The numbers in 5 are from the first round; the last run is under "Fix round 1". The seven-module upgrade was run before three late, small changes:
the word "Draft", the picture fix and the phone rule. The first is
covered by a test; the other two were seen in the browser.

## Browser walk
Local copy, signed in as HR and payroll manager. No script errors in the console.

| What | Result |
|---|---|
| People, Contracts, Contract lifecycle, Probation cards | one button each; amber dots on the right ones |
| Employee page, contract page, four drawers | one button, covering nothing, at 1,440 px |
| PayAI above each kind of drawer | docked at 1,440 px on all four; floating at 1,100 px on the employee drawer; sheet at 390 px on the probation drawer: usable |
| Escape | PayAI closes first and focus goes back to the button; then the employee and contract drawers close |
| Failed change | soft sentence and a ticket offer; the hidden note is not on the page |
| Ticket form | opens with the question, the answer and two pictures that show the drawer. No ticket was sent |
| Desk switched off | no buttons; drawers and PayAI sit as before |
| Vietnamese, 390 px | Desk text all Vietnamese; no sideways scroll |

Fixed during the walk: at 390 px the button squeezed the contract drawer and page headers. It now sits under the row.

## Where the product differs from the brief
1. **Two new dependencies**: `pb_employee_vault` and `pb_contracts`, because the gates call their own rules. A site that has
   the Desk but not these two gets them installed on upgrade. Check this before release.
2. **"Pay category" is on no form.** The field people see is "Employee category", so that is what is named.
3. **An HR officer alone cannot read contracts.** The contract subject answers `no_access`, and the employee subject says
   nothing about contracts or the pay run (E5). The same holds for a role limited to one team, for people outside the team.
4. Every sentence about the pay run, and its dot, names the company. If a contract runs with another company, or one might
   be hidden from the asker, nothing is said.
5. Working hours, category and wage cannot be empty in this database, so those branches are tested on an unsaved record.
6. People and Contracts boards have no table of their own. The standard full lists already get buttons from `desk_list.js`.
7. While the Desk is on and PayAI is docked (1,280 px and wider), an open drawer moves left so both can be read.
8. The two board drawers have no Escape of their own today. Escape closes PayAI; the drawer keeps its own close button.
9. Found and fixed on the way: a person's name typed into a question reached the AI. The gates now add the name to the
   list that is blanked first. The card also showed "New" for a draft; it now uses the screens' word, "Draft".
10. The library that draws the picture cut the top off a drawer. The copy it draws from now holds the drawer whole.

## Open
- A picture is given up after 8 seconds, as before. On this overloaded laptop some were missed; unloaded it takes about 2 seconds.
- Not walked in a browser: the HR-only sign-in (covered by tests), Safari, Firefox, a screen reader. AI wording was not tried
  with a real model; the AI connection is off on this copy.
- The Python tests of `pb_learn` were run by the independent check: 469 run, 15 failing, the same 15 as without this phase.
- Seen, not touched: English left in the Vietnamese probation and employee drawers ("In probation", "Draft", "Running").
- Before release: full upgrade on a server clone, and dependency point 1 on every site.

## Local copy
Database `pdesk_p7` is left in place (jobs and mail off, web server stopped). It holds two made-up sign-ins,
`p7.walk@example.invalid` (HR and payroll manager) and `p7.hr@example.invalid` (HR officer only): set a new password for them
before walking. Test records: employee "DEMO Nobody Yet", draft contract "DEMO P7 draft" that overlaps a running one, a
failed job change for Dewi Anggraini, and an end date of 20 Jan 2027 on Adika Nadhif's contract.

## Fix round 1 (26 Dec 2026)
Changed: `desk/checks_people.py`, `desk/registry.py`, `desk/answer.py`, `models/payai_desk.py`, `i18n/vi_VN.po`,
`tests/test_desk_people.py`, all in `pb_payai_desk`. The release list is unchanged.

| Item | What it does now | Test |
|---|---|---|
| B1 | A change that is still open is judged by its own `approval_state`: pending or stuck = waiting, approved = could not be made, anything else = neither. All six kinds, the bank answer and the dots | `test_21` (job change), `test_22` (bank), contract `test_11` (contract change): sent on the product's own door, approved through the engine, refused by the product, no state written. `test_23`: neither |
| S1 | Contracts are read in every company. Silent when one runs elsewhere, or when the product's own contract count differs from what the asker sees. Otherwise all sentences and the dot name the company | `test_08`, `test_08b`, `test_08c` |
| S2 | The pay run's own list of people working here from another company (`_segment_hosts`) silences answer and dot. One read for each company, none for each person | `test_08d`; the asker there cannot read the stretch |
| S3 | `change_failed` only when the asker's rules would show them any change of that kind for that person, whoever made it | security `test_05d` |
| S4 | An administrator who opens somebody else's case about their own record, second employment or contract gets the ordinary refusal | security `test_05c` |
| S5 | "Oneself" is the login or the same `pb_person_id`. If the asker's own records cannot be read for certain, nothing is said about changes | security `test_05b` |
| S6 | `desk_subject(…, guess=False)` for employees and contracts: an unmatched typed question gives `other`. Approvals and leave are as before | `test_25` |
| S7 | "Month" has its code reference | `test_26` loads the Vietnamese for every text in the file |
| P1 | A scheduled change that failed: the note says it is tried again by itself, and sent back after three days | `test_24`: the real start job, with the start itself made to fail |

**Each test fails without its fix.** The 14 new or changed tests were run against the old `checks_people.py`, with the old
"Month" entry: 14 failed, each on the fault it is there for.

### Things to know
1. **The reason in the support note.** It is copied from the approval only when the asker may open that approval; otherwise the
   note says "The approval holds the reason." A reason with any digit in it is left out whole, because the reason for a contract
   change quotes the old and new pay (E3); the note then names the request to read it on (changed in fix round 2).
2. **A dot can be missing where the answer is there.** For a list, approvals are read at once and as the asker. Somebody who may
   see the change but not its approval gets no dot, and still gets the right answer when they ask. The other way would be
   one read for each row.
3. **Contractors and other uncounted employee types** (not employee, student or trainee) are left out of the product's own
   contract count, so nothing is said about their pay run.
4. **HR without the payroll role cannot read bank changes at all**, so for them the bank answer is "no bank account saved" with
   no word about a change.
5. **No record rule for S4.** Reading the case model directly is still open to a system administrator. A rule cannot do it
   cleanly: it would have to find the reader's employments and contracts inside the rule, through a field that is not on every
   site, reading tables this role may not open; and rules are kept in memory, so a new link would be missed. The
   closed door is `rpc_case`. If direct reading must be closed too, take the case model away from that role.
6. A change that the product marks approved although its follow-up failed (a contract extension whose new contract could not be
   prepared) leaves no trace the Desk can read, so nothing is said about it (read in the code, not run).
7. Pay, personal details and extension changes go through the same code and the same approval field, but a real failing
   approval was run for three kinds only: job, contract and bank.

### Tests as run
| What | Result |
|---|---|
| Upgrade of `pb_payai_desk` on `pdesk_p7` | 0 errors |
| `pb_payai_desk` Python, in two runs | 144 run (96 + 48), 0 failed, 0 errors |
| New tests against the old code | 14 of 14 fail |
| Node: Desk | 161 passed, 0 failed |
| `gen_learn_data.py --check` | up to date |
| No `sudo()`, `with_user` or SQL in `desk/`; Vietnamese file reads, 260 entries, none empty | pass |

Not repeated: the browser walk (no screen code changed) and the seven-module upgrade (only `pb_payai_desk` changed).

## Fix round 2 (26 Dec 2026)
Changed, all in `pb_payai_desk`: `desk/checks_people.py`, `models/payai_desk.py`, `i18n/vi_VN.po`, `desk_case.js`,
`desk_pictures.js`, `desk_rows.js` (one export), `desk.scss`, and the tests. The release list is unchanged.

| Item | What it does now | Proof |
|---|---|---|
| 1 (C1) | A block reason with any digit stays out of the support note. The note says: "The reason has a number in it, so it is left out here. Read it on the request (reference)." A reason without a digit is kept | contract `test_11`: a real failure, 4500 to 4800 while somebody sets 4600; then "73 519", "73'519", "950", "12.500.000", a hard space, "Step 2" |
| 2 (C2) | Only a job change that still waits for its first day "starts on" a day. Pay changes are out of that answer; a waiting pay change shows "Made on" | `test_27`: pay change approved, applied, taken back. `test_28`: job change started by the real job, taken back, cancelled |
| 3 | The button sits beside the name. The card keeps that room free and puts what does not fit on a second line | table below |
| 4 | Expanded with PayAI docked, the drawer is as wide as the place left of PayAI | table below |
| 5 | A ticket after an unrelated question: "No clear reason yet." The server gives no support note for it. The earlier answer stays in the conversation part of the ticket. After a real answer nothing changed | node D10; `test_no_note_with_an_unrelated_question` (approvals); seen in Chrome, EN and VI |
| 6 | For a page or a drawer the card shows the start of the header. Header not on screen: no small picture. The ticket still gets the whole picture | node D2b; seen in Chrome |

### Measured in Chrome (`pdesk_p7`)
Every round button against every piece of text, control, icon, badge and photo on its card. "Covered" is the number of overlaps.

| Cards | 1440 | 1440 docked | 1280 | 1280 docked | 390 |
|---|---|---|---|---|---|
| Contracts (20) | 0, 9 px free | 0, 15 px | 0, 9 px | 0, 41 px | 0, 6 px |
| Contracts, To check (12, with their two buttons) | 0, 9 px | 0, 15 px | 0, 9 px | 0, 41 px | 0, 6 px |
| People (60) | 0, 13 px | 0, 10 px | 0, 13 px | 0, 24 px | 0, 6 px |
| Lifecycle (1) | 0, 102 px | 0, 84 px | 0, 86 px | 0, 89 px | 0, 75 px |
| Probation (7) | 0, 35 px | 0, 35 px | 0, 35 px | 0, 35 px | 0, 105 px |

All in English. In Vietnamese: Contracts (To check) and People at 1440, both ways, and at 390: 0 covered.
With the Desk off a Contracts card is as before (70 px high, one line, same margin).

| Drawer, PayAI docked | 1440 expanded | 1280 expanded | 1280 normal |
|---|---|---|---|
| Employee | 0 to 1020 (PayAI starts at 1020) | 0 to 860 (PayAI at 860) | 40 to 860 |
| Contract | 0 to 1020 | 0 to 860 | 40 to 860 |

Nothing in a header or body was past either edge. The photo starts at 24 px. Employee expanded at 1440 was also seen in Vietnamese.
The Expand button of the contract drawer comes from `pb_form_studio_contracts`, which is not on `pdesk_p7`. It was tried on a
second copy with that module installed; the copy is deleted.

| Small picture | Size on the card | Ticket picture |
|---|---|---|
| Expanded employee drawer, 1440 | 460 px of the header shown at 363 px, name and chips readable | 1020 × 900, the whole drawer |
| Contract page, 390 (VI) | 278 × 150 px of the header, name readable | 556 × 1430, all of it that is on screen |
| Employee page, 390 (VI) | 278 × 150 px of the header, name readable | 556 × 1544, all of it that is on screen |

### Things to know
1. While the Desk is on, narrow People and Contracts cards are taller: 119 px instead of 70 at 1440 docked, about 200 px at 390. In
   return the names show there, which they did not before.
2. A scheduled job change that could not start has its date in the reason, so that reason is left out of the note too.
3. The support note is chosen by the last question. Setup answer, then an unrelated one, then a ticket: no note.

### Tests as run
| What | Result |
|---|---|
| Upgrade of `pb_payai_desk` on `pdesk_p7`, final code | 0 errors |
| `pb_payai_desk` Python, two runs side by side on two copies | 147 run (69 + 78), 0 failed, 0 errors |
| Python tests against the old code | contract `test_11`, `test_27` and the support note test fail. `test_28` passes: the job change was already right, the test keeps it so |
| Node: Desk | 167 passed, 0 failed. With the old rules put back in `desk_case.js`: 4 fail |
| `gen_learn_data.py --check` | up to date |
| No `sudo()`, `with_user` or SQL in `desk/` | pass |

The layout (3, 4) has no automatic test; it was measured in the browser. Not tried: other browsers, a real phone, a real AI model.

After this round: web server stopped, `pdesk_p7` kept, second copy and screenshots deleted. No ticket was sent. `p7.walk` has a
new random password and English as its language.
