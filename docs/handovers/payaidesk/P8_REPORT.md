# PAYAI DESK P8 report — a person or contract always has an answer

Built in the worktree only. Not committed, not pushed, no server touched, no version bumps, no migrations.
Fix round 1 is at the end. Where it changed something, it replaces the text above it.

## What a person sees now
- An employee card offers up to 5 ready-made questions, also when nothing is wrong. Problems come first.
- The live case (contract ended 22 Dec, bank, login and manager in place) now gets: "This person's contract with (company)
  ended on Tue 22 Dec 2026. A pay run for December 2026 can still take them, up to that day. A pay run for January 2027
  leaves them out."
- New employee answers: this month's pay run (with the newest payslip: month, run, status), who approves time off, why it does
  not go to somebody else (soft sentence and a ticket), manager, time off that is waiting and for whom, pay scheme, contract
  dates, bank account saved, login switched on.
- New contract answers: running, end date or no end date, pay scheme.
- The quiet card and the unsure card show up to 3 questions as buttons, then Raise a ticket and Close the Desk. The sentence is now:
  "PayAI could not match your question to this record. While the Desk is open, PayAI only looks at this record."
  A question that was pressed goes away from the cards; when all are pressed they are offered again (fix round 1).

## Files
- New in `pb_payai_desk`: `desk/leave_route.py`, `tests/test_desk_everyday.py`.
- Changed in `pb_payai_desk`: `desk/__init__.py`, `desk/checks_people.py`, `desk/registry.py`, `models/payai_desk.py`,
  `i18n/vi_VN.po`, `desk_cards.js`, `desk_case.js`, `desk_words.js`, `tests/__init__.py`, `tests/test_desk_people.py`,
  `tests/js/desk.test.mjs`.
- Lesson: `docs/tutorial_poc/author/data.js` (`askdesk`), generated `learn_content.json`.

**Release list:** pb_payai_desk, pb_learn.

## Numbered checks
1. **All Desk Python tests: pass.** 172 run on the final code, 0 failed, 0 errors. 25 are new (16 everyday, 9 time off).
   The first full run had 4 failures and 1 error; see "Found and fixed".
2. **New answers, there when true and absent when unknown: pass**, for most. The two limits are under "Open".
3. **The live case and a healthy person: pass.** The healthy person has at least 4 questions.
4. **The three real questions: pass** with the stand-in model. The right answer is on offer each time. No real model was tried.
5. **Access and leaks: pass.** Wage, account number, typed leave reason and the kind of leave are in no return and no AI message.
   The new facts and names stay out of the AI message; it gets a general line for each answer instead.
6. **Dots: pass.** Same number of queries for 1 and for 80 employees. The new answers never add a dot.
7. **Time off route writes nothing: pass** (in the test, and in a fresh process on `pdesk_p8`), and gives the same people as a real request in the test.
8. **Node: pass.** Desk 174 passed, 0 failed. Eight `pb_learn` suites, 0 failed.
9. **`gen_learn_data.py --check`: up to date.**
10. **No `sudo()`, `with_user` or SQL in `desk/`: pass.** No new text people can see has the forbidden brand name.
11. **Vietnamese: pass.** No text without an entry, no entry without a text.
12. **Upgrade of the two modules on `pdesk_p8`, final code: 0 errors.**

## Browser walk
Local copy, signed in as HR and payroll manager, AI connection off.

| What | 1440 EN | 1440 VI | 390 EN | 390 VI |
|---|---|---|---|---|
| Employee whose contract ended: card with 5 questions | yes | yes | yes | yes |
| Pressed answers | all 5 | all 5 | not pressed | pay run |
| Typed question, no match: sentence, 3 buttons, 2 links | yes | yes | yes | yes |
| Healthy employee: 5 questions, all pressed | yes | not walked | not walked | not walked |
| Contract, running and ended | yes | not walked | not walked | yes |

- No sideways scroll at 390 px. All Desk text Vietnamese in Vietnamese. No script errors from the Desk.
- Lowest text contrast measured on the cards: 6.2 to 1 (390 VI), and never under 4.5 (1440 EN).
- The set-up answer has one solid button (Raise a ticket). Its hidden support note is not on the page. No ticket was sent.

## Found and fixed
- "Why does time off not go to somebody else" was offered where all time off is approved at once and there are no steps.
- The contract dates check tried to read contracts for people without that right, which filled the log with refusals.
- The other failures were mistakes in the tests.

## Where it differs from the brief
1. **The three named routes for time off were not used.** `preview_request` creates a leave, the engine's `preview` needs the approval
   set-up role, and `effective_path` was not enough alone. `leave_route.py` builds one day off, today, in memory and
   puts it to the engine's own helper methods. **Please check this file hardest:** the engine finds the approvers with its own
   rights, as it does for a real request. An answer leaves the file only if the asker can read the path and every name.
   These are private helpers of the engine, so a change there can silence or break this answer; test 7 watches it.
2. **Kinds of leave are never named**, even when they differ. The card says "Some kinds" and lists the ways.
3. **The answer is for one day off, today.** It adds: "Some requests go another way, for example a long one, or when somebody
   is away."
4. **Pay run wording.** It says a pay run "can take" a person, never that it did. Months are calendar months, as in P7. With no pay
   scheme it does not say "can".
5. Order inside the problems moved a little: "no manager" now comes before "no pay scheme", "no bank account" and "no login".
   The manager question now reads the same with and without a manager.
6. A contract gets fewer questions than a person: often 1 to 3. Pay run and manager are asked on the employee.

## Left out on purpose
- **Who approves time off:** nothing is said where the company does not use the approvals engine for leave, no path is set, nobody
  can be found, an approver is switched off or has no backup, or the asker may not read a name.
- **Payslips:** nothing for people who would not see every payslip of the person. The pay run name shows only if they may open the run.
- **Pay run:** nothing if a contract may be hidden from the asker, or one is with another company (P7 rule).
- **Waiting time off:** only what the approvals screen shows the asker. "None is waiting" is never said, and a stuck request is not
  mentioned.
- **Why one pay run left somebody out** is never claimed.

## Open
- **Without the AI, a typed question is not guessed.** All three real questions then lead to the card with buttons. With the AI on, the
  match depends on the real model, which nobody has tried with these answers.
- A kind of leave that the asker cannot see could, in theory, go another way than the answer says. The access rules of a site decide
  if that can happen; it was not seen here.
- Seen in tests only, not in the browser: the quiet card on approvals and leave, the unsure card, waiting time off, pay scheme.
- Not tried: Safari, Firefox, a real phone, a screen reader. The Python tests of `pb_learn` were not run; only one lesson text changed.
- Before release: check on a server clone, best with a company that has its own time off paths.

## Local copy
`pdesk_p8` is left in place with the final code; all jobs and mail servers are off, the web server is stopped. Company "DEMO Builder
Empty": sign-in `p8walk` (HR and payroll manager; set a new password first), employees DEMO Quinn Sample (contract ended 22 Dec 2026),
DEMO Hana Healthy (running contract, no login) and DEMO Bao Boss (manager). The test copy, the password file and all screenshots
are deleted.

## Fix round 1 (27 Dec 2026)
After `P8_CHECK.md` and `P8_WALK.md`. Changed, all in `pb_payai_desk`: `desk/checks_people.py`, `desk/leave_route.py`,
`desk/answer.py`, `models/payai_desk.py`, `desk_case.js`, `i18n/vi_VN.po` and the tests. `desk_pictures.js` was changed by the
coordinator, not by me. The release list is unchanged.

| Item | What it does now | Test |
|---|---|---|
| M1 | Contract ended, and a normal payslip covers the last day: "The payslip for December 2026 is there. Its status is: Done.", the neutral question, no problem. The same sentence for somebody still employed. Who may not see payslips gets the neutral question and the same words whether or not one exists | everyday `07b`, `07c`, `07d` |
| S1 | This month first, then the end date, then the next months. A problem still begins with the end date, because that is the reason asked for | `02` |
| S2 | A hand-over that covers today is followed, with the engine's rules: a stand-in who may not decide is not used, and somebody who already approved as a stand-in counts as having approved | time off `10`, `11`, `12`; `10` and `11` against requests really sent in and approved step by step |
| S3 | While pay for today's month is being worked out, the answer is for the first later month where it is not. The sentence now also names "one for days whose pay is already being worked out". No such month within a year: silent | time off `13`, against a real request for each kind of day |
| Long gap | "Pay runs from January 2027 to February 2027 leave them out. Their next contract starts on Mon 1 Mar 2027.", and a problem when the contract has ended and there is no payslip | `03b` |
| Two contracts | One line for each contract in the facts | `03c` |
| "Goes only to…" | With some kinds approved at once: "Some kinds of time off for this person are approved at once. The kinds that need approval go only to the people on their approval steps." With most approved at once the question is not offered. The support note no longer says nobody else is asked; it says to check first if the person meant is among those named | time off `03`, `14` |
| More than four ways | A last line: "More ways, not listed here: 2" | time off `15` |
| D11 | "Their next contract is still a draft." | `03` |
| Same buttons twice, F2, F3 | First the questions no card has shown, then the ones shown longest ago, only unpressed ones. All pressed: they are offered again. Buttons stand on the newest quiet or unsure card only. The server sends the questions beyond the first 5 (or 3) as `more` | node D2d; everyday `12` |
| F4 | "One way", "Another way", "A third way", "A fourth way", EN and VI | time off `04`, `15` |
| F1 | Node tests for `twin`. I read the code and found nothing wrong | node D2c |

Also fixed: the payslip status stood in English in the Vietnamese card ("Done"). Seen in the browser; tested in `07b`.

### Not fixed, and why
1. **Speed with many kinds of leave.** 66 kinds took 1.4 to 1.5 s and about 700 database reads, nearly all inside the time off and
   approval modules (which path a kind uses is looked up again for each kind). A saving needs a change there, or skipping
   kinds, which could give a false answer.
2. **First names that are ordinary words.** Not simple. "Lý" is also in "quản lý" (manager). Taking it out would break the very questions
   P8 is for; keeping it out only when written with a capital fails at the start of a sentence. Full names are still taken out.

### Things to know
1. **What counts as the payslip:** same company, not cancelled, and it covers the last day of the contract, or the last day of the month.
   A top-up, an extra run or a mid-month advance does not count: the fact then says "December 2026, an extra payslip". After a
   refund, or when the kind of run cannot be read, nothing is claimed either way.
2. **A stand-in is named alone**, without saying for whom: who handed over to whom is only open to the two people themselves.
3. On a company's older route without approval rules, a stand-in who would be asked and then refused makes the Desk silent.
4. When exactly three questions are left unpressed, two unmatched questions in a row do show the same three, but only on the newest card.
5. If a stand-in of step 1 also holds step 2 and nobody may approve twice, a real request stops at step 2. The Desk says nothing.

### Tests as run, on the final code
| What | Result |
|---|---|
| `pb_payai_desk` Python, with the upgrade of `pb_payai_desk` and `pb_learn` | 183 run, 0 failed, 0 errors. 11 are new |
| Node: Desk | 193 passed, 0 failed |
| Node: eight `pb_learn` suites | 904 passed, 0 failed |
| `gen_learn_data.py --check` | up to date |
| No `sudo()`, `with_user` or SQL in `desk/`; Vietnamese complete; no forbidden brand name | pass |

**Chrome, own copy:** 1440 EN and 390 VI, employee cards only. Seen: the payslip answer, the two ways, the new soft sentence, the
questions beyond the first five on the quiet card, buttons on the newest quiet card only. No sideways scroll at 390, no script
errors. Not seen in Chrome this round: a stand-in, a month being paid, the long gap, two contracts, the unsure card, contracts
and approvals, "all pressed" (node test only).

The copy `pdesk_p8b`, a second one for the browser, their files and the screenshots are deleted. `pdesk_p8` was not touched, so
it does not have the code of this round loaded: upgrade `pb_payai_desk` there before looking again.

## Fix round 2 (27 Dec 2026)
After `P8_CHECK2.md` and `P8_WALK2.md`. Changed, all in `pb_payai_desk`: `desk/checks_people.py`, `desk/leave_route.py`,
`desk/answer.py`, `models/payai_desk.py`, `desk_case.js`, `desk_pictures.js`, `i18n/vi_VN.po` and the tests. The release list is
unchanged.

| Item | What it does now | Test |
|---|---|---|
| N1, part of the month | The fact gives the days: "Newest payslip: Tue 1 Dec 2026 to Tue 15 Dec 2026". The question stays "Why is this person's payroll not made?" with "can still take them": no payslip covers the last day | everyday `07e` |
| N1, another company | A payslip there makes it "cannot be told": neutral question, no "still", no payslip fact | `07f` |
| N1, refund | Never the newest payslip. When a refund is as new as the newest payslip: neutral question, no "newest" fact. A refund of an older month changes nothing | `07g` |
| N2 | A draft is "their next contract" only when it starts after the last day | `07i` |
| N3 | Ended last month: the answer adds "The payslip for December 2026 is there. Its status is: Done." or "A pay run for December 2026 can take this person, up to Thu 31 Dec 2026.", with the payslip facts. Also when a next contract is known. Who may not see payslips gets the same words whether or not one exists | `07j` |
| February skipped | "Pay runs from February 2027 to March 2027 can take them, up to that day." | `07k` |
| Pay periods that are not calendar months | Seen from the newest ordinary payslip. Then no month is named that could be wrong: only the payslip with its days, the end date, and "A pay run can take them only for the days up to that day." | `07h` |
| "Some requests go another way" | The same steps are walked once more for a long request and for days being paid. Each example is given only when other people would be asked. Neither: "A request can go another way when somebody is away." | time off `16` (approval paths), `17` (older route) |
| W3 | "… only to the people on its approval steps, and to whoever stands in for them." Both sentences, EN and VI | time off `03`, `14` |
| First quiet card | Among the questions the first card left out: pay (also pay scheme and bank), time off, manager, then the rest | everyday `12b`; node D2d |
| Pictures (a) | The pressed kind of record and number go to `takePictures`. No record picture unless the row on the page and its twin in the copy both still carry them | node D2c |
| Pictures (b), W1 | Nine points of the name part are looked up in the copy. Something else on top of one of them: no small picture. The ticket still gets the whole record picture, so there the search bar can still be seen over the name | node D2c |

`keepPlace`, the 8 second limit, speed and ordinary-word names are as they were.

### Things to know
1. **A payslip with another company that the asker may not see** cannot be taken into account: nothing tells the Desk about it.
2. **Pay periods** are only known from a payslip. Before the first one, or for somebody who may not see payslips, calendar months are used,
   as the pay run screen offers them.
3. **The first quiet card** still starts with questions no card has shown. When the first card already had pay, time off and
   manager, it starts with pay scheme and bank.
4. "Somebody is away" stays in the sentence for every company: anybody can hand over to a stand-in.

### Tests as run, on the final code
| What | Result |
|---|---|
| `pb_payai_desk` Python, with the upgrade of `pb_payai_desk` and `pb_learn` | 193 run, 0 failed, 0 errors. 10 are new |
| Node: Desk | 201 passed, 0 failed |
| Node: eight `pb_learn` suites | 904 passed, 0 failed |
| `gen_learn_data.py --check` | up to date |
| No `sudo()`, `with_user` or SQL in `desk/`; Vietnamese complete; no forbidden brand name | pass |

**Chrome, own copy, 390 x 844 as a phone, English:** an employee card clear of the search bar: picture with the name. The same card with
the bar over its name, its top half or its foot: no small picture, and the ticket picture was still made. Both also by pressing the
round button. Another record handed over, or the row given to another person while the picture was being made: only the picture of the
screen. A contract card and the contract drawer: still a small picture. No script errors on the contracts screen. The first picture after a page load
once ran into the 8 second limit; later ones took 5 to 6 s on this busy Mac.
Not seen in Chrome: the new sentences, Vietnamese, 1440, approvals. They are covered by tests only.

The two copies, their files, the password file and the screenshots are deleted. `pdesk_p8` was only read, so upgrade
`pb_payai_desk` there before looking again.
