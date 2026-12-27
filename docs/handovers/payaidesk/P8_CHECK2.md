# PAYAI DESK P8 — second independent check (after fix round 1)

Checked 27 Dec 2026 on the uncommitted work on top of `46c12eb09`, on an own copy (`pdesk_p8d`). No code was changed.

## Verdict
**No must-fix left. M1, S1, S2 and S3 are fixed, and the picture of the wrong person did not come back in 37 pictures of rows and one of a drawer.**
Three should-fix faults remain in the pay run answer. The first two can put a wrong or contradicting line on the card, so I would
fix them before release. Both are small changes in `desk/checks_people.py`.

## Old faults

| Fault | Now | How it was checked |
|---|---|---|
| M1 "Why is payroll not made?" although it was made | **Fixed** | Contract ended 22 Dec. Payslip draft, waiting, HR pending, done: neutral question, no problem, "The payslip for December 2026 is there". Cancelled: a problem again. See N1 for a payslip that covers part of the month |
| S1 the answer skips this month | **Fixed** | Ends 15 Jan: December, then the end date, then January and February. 77 pairs of today and end date around month ends: no month named was wrong |
| S2 stand-in not named | **Fixed** | Against real requests, approved step by step: 34 set cases and 37 random paths, see below |
| S3 extra payroll step for everybody | **Fixed** | Pay run in each of its four states: always the manager only, the same as a real request on an ordinary day. Another company's pay run changes nothing |
| Small 1: same buttons twice | **Fixed** | Buttons only on the newest quiet or unsure card |
| Small 2: long gap | **Fixed** | Next contract from 1 day to 13 months later: the right months are named |
| Small 3: two contracts as one | **Fixed** | One line for each |
| Small 4: "goes only to…" | **Fixed** | Some kinds at once: new sentence. Most at once: not offered. Support note reworded |
| Small 5: more than four ways | **Fixed** | 7 ways: four listed, "More ways, not listed here: 3" |
| Small 6: how-to wording (D11) | **Fixed** | "Their next contract is still a draft." But see N2 |
| Small 7: speed | **Not fixed** (builder says so) | 67 kinds of time off: 1.8 s for one look on this busy Mac |
| Small 8: first names that are also words | **Not fixed** (builder says so) | Not probed again in Vietnamese |
| Walk F1: picture of another person | **Fixed** | See "Pictures" |
| Walk F2, F3, F4 | **Fixed** | Buttons come back when all are pressed; the other questions are reached; the ways have different names |

**S2 in numbers.**

| | Same people, same order | Desk silent | Could not be compared to the end |
|---|---|---|---|
| 34 set cases | 27 | 2: the real request was stuck there | 5: in 2 my own test requests clashed, in 3 the stand-in was refused when approving |
| 37 random paths | 35 | 0 | 2: the stand-in was refused when approving |

I looked closely at one of the refused ones: the person asked was the one the Desk named. No case showed the Desk naming somebody who
was not asked. Covered: one day only, ended yesterday, starts tomorrow, two at once, the stand-in is the employee, a chain put
in by force, a stand-in who is switched off, a hand-over in another company, and "nobody approves their own" switched off.

## New faults

### Must
None.

### Should

**N1. The contradiction of M1 is still there when a payslip covers only part of the month.**
- **Steps:** contract closed, ended 22 Dec 2026. One payslip for 1 to 15 Dec, Done. Open the employee as payroll manager.
- **Happens:** a problem, "Why is this person's payroll not made?" and "A pay run for December 2026 can still take them". The facts below say:
  Newest payslip December 2026, Done. The same with a payslip for 21 Nov to 20 Dec.
- **Should:** the sentence is right, but the fact must say which days the payslip covers, for example "1 Dec to 15 Dec 2026".
- **Also:** a payslip with another company gives the same contradiction. The answer looks only at the person's company, the
  facts at every company. After a refund the "newest payslip" is the refund itself, with no word that it is one.
- **Where:** `desk/checks_people.py` 354–373 (facts) against 343–350 (answer).

**N2. "Their next contract is still a draft" is said about an old draft that is not next.**
- **Steps:** contract 1 Jan to 22 Dec 2026, closed. An unused draft from 1 Jan 2025 with no end date.
- **Happens:** the answer ends with "Their next contract is still a draft."
- **Should:** say nothing. The older pay run check already has this rule (lines 692–694: a draft counts only when it starts after the
  ended contract).
- **Where:** `checks_people.py` 767–768. Not caused by the fixes: the condition was there before, the wording is new.

**N3. A contract that ends on the last day of a month gets no useful answer a day later.**
- **Steps:** contract ended 31 Dec 2026, no December payslip, asked on 2 Jan 2027.
- **Happens:** "Why is this person missing from this month's pay run?" and "No contract runs in January 2027." Not a word that a pay run for
  December can still take them, or whether the December payslip is there. The card is the same with a Done payslip.
- **Why it matters:** the last day of a month is a very common end date, and December pay is often made in early January. This is the
  live question again. Nothing said is untrue. The rule is from P7.
- **Where:** `checks_people.py` 704–708; `check_pay_run_now` stops at 762.

### Small
1. **A month is skipped.** Today 30 or 31 January, contract ends 1 or 2 March: January, March and April are named, February is not. Only
   on the last days of January. Lines 796–798.
2. **Pay periods that are not calendar months.** Payslip 21 Dec to 20 Jan, ended 22 Dec: "The payslip for January 2027 is there" and
   "A pay run for January 2027 leaves them out" stand together. The pay run screen offers calendar months but accepts other
   dates. Lines 774 and 799–804.
3. **"Some requests go another way, for example a long one, one for days whose pay is already being worked out…"** is shown also when
   the company has all these extra checks switched off. A real request of 15 days then went the ordinary way. Line 895.
4. **The first quiet card offers the least likely questions.** It starts with those the first card did not show. When the pay
   question is not matched, the buttons are the last ones on the list. The better ones are on the card above. `desk_case.js` `_others`.
5. **Small picture without the name.** On a phone, when the pressed card is half under the search bar that stays at the top, the small
   picture shows the search bar. It never showed another person. `desk_pictures.js` 222–223: only the edge of the window is
   looked at, not what covers the card.
6. **By reading only:** the picture is checked against what the row says when it is TAKEN, not when it was pressed. PayAI can wait up to
   two minutes for another answer first (`desk_case.js` `look`). If a screen gave the same element to another person
   meanwhile, that person would be pictured. I found no screen where it can be done by hand. Handing the pressed record to
   `takePictures` would close it.

## Pictures
Each row got its own colour, and the colour in the picture was compared with the row that was asked for. The real picture code
ran in Chrome, with only its 8 second limit made longer.

- 37 pictures of rows: Employees at 1440 and 390, Employees inside the People hub at 390, the time off list and the approvals inbox
  inside the Home hub at 1440. Top, middle and end of the page, first, middle and last row on screen, including boxes that scroll by
  themselves. **None showed another record, and each time there was a picture.** Four of them were of a row fully or partly behind
  the bar at the top, so they show that bar; three of those rows cannot be pressed there.
- An employee drawer over a scrolled list that also holds the same person: right in both sizes, with the name.
- Rows taken out because they are below the screen: the boards place cards row by row, so what is taken out comes last and the
  order holds. By reading; the contracts board had no cards on my copy.
- **8 second limit.** On this very busy Mac a picture took 2 to 14 s, longest at the end of a long list. With the real limit, three
  tries in a row gave no picture. The limit is older than P8. Worth one look on a slow laptop.

## Checked and good
- **`pb_payai_desk` Python tests, once in full, with the upgrade of both modules: 183 run, 0 failed, 0 errors. Desk node tests: 193 passed,
  0 failed.** `gen_learn_data.py --check`: up to date.
- **Who may not see payslips cannot tell.** Three such people, with no payslip, done, draft, cancelled and top-up: every word of the card,
  the answers and the AI message stayed the same.
- **Quiet and unsure buttons:** with 0, 1, 4, 5 and 9 questions, all pressed, and doubles from the server: no
  dead end while there is a question, never the buttons on two quiet cards.
- **Text:** no forbidden brand name in new visible text and no customer name in the changes. 344 Vietnamese entries, none empty;
  the new ones read naturally. No `sudo()`, `with_user` or SQL in `desk/`.

## Seen, not from the Desk
A stand-in without time off rights is asked to approve, but approving from the time off record is refused: they may not read it.
They can read the approval request. Whether the approvals inbox lets them approve was not tried.

## Not checked
- A real AI model. The whole press-to-card road in Chrome: the picture code was called directly.
- Contracts page, contracts board and probation board pictures; the contract drawer; the phone drawer; Safari and Firefox.
- The eight `pb_learn` node suites and the `pb_learn` Python tests.
- The tests on another date than today.

Port 8194 was taken by another session after the test run, so the probes ran on 8195. The copy `pdesk_p8d`, its files, the probe
scripts and the screenshots are deleted. `pdesk_p8` was only read, to make the copy.
