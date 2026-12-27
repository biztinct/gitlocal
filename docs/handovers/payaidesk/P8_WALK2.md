# PAYAI DESK P8 — second browser walk (27 Dec 2026, checker, after fix round 1)

**Verdict: F1 is fixed. No card or ticket picture showed a different record from its title. F2, F3, F4 pass. The answers
match the records.** Left over: one picture fault where the name is covered, and pictures that are sometimes missing
(seen on a very busy computer, so not judged).

Local copy `pdesk_p8` (upgraded `pb_payai_desk`, `pb_learn`; jobs and mail off), 127.0.0.1:8192, Chrome, sign-in `p8walk`.
Widths: 1440 x 900; 390 x 844 as a phone (mobile and touch, sharpness 2 and 3); 390 x 844 as a plain narrow window.
The computer was busy with other work (load 18 to 113 on 12 cores).

## F1: pictures

Lists were 26 people, 26 contract rows and 21 approval requests, all longer than the screen. Pictures were looked at by eye.

| Where | 1440 | 390 phone | 390 narrow |
|---|---|---|---|
| Employees, top / middle / end | 9 of 9 right | 8 right, 1 with no card picture (right on retry) | 1 right, 1 no picture |
| Contracts, top / middle / end | 9 of 9 right | 9 of 9 right | not walked |
| Approvals, top / middle / end | 9 of 9 right | 3 at top right; middle and end had no picture | 1 right, 1 no picture |
| Contract drawer | right | right | not walked |
| Employee drawer | right | right, but twice no picture first (8 to 11 s) | not walked |
| Ticket form, record picture | right (Employees, both drawers, Approvals) | right (Employees, Contracts, both drawers) | not walked |
| Ticket form, whole screen | right | right | not walked |

At 1440 the ticket was opened from a row, both drawers and an approval. No ticket was sent. The pictures were taken in
English; Vietnamese changes only the words on the screen (its ticket form at 390 was read, and had no pictures that time).

## Cards

"pass" = text right and in the right language, lowest contrast 6.18 to 1, no sideways scroll, no clipped text, no "Odoo",
no raw codes.

| Card | 1440 EN | 1440 VI | 390 EN | 390 VI |
|---|---|---|---|---|
| Employee card and every ready-made question | pass | pass | pass (pay questions) | pass (pay, approver questions) |
| Quiet card, two unmatched in a row: buttons on the newest | pass | pass | pass | pass |
| Ended this month, no payslip (Quinn) | pass | pass | pass | pass |
| Ended this month, finished payslip (Dana) | pass | pass | pass | pass |
| Ends next month (Nina) | pass | pass | pass | pass |
| Next contract after a long gap (Gus) | pass | pass | pass | pass |
| Time off with a stand-in for today | pass | pass | pass | pass |
| Waiting time off | pass | not pressed | pass | not pressed |
| Contract card, quiet, unsure | pass | pass | pass | pass |
| Approval card, both questions, quiet, unsure | pass | pass | pass | pass |
| Employee unsure card | pass | pass | pass | pass |

- **F2:** with all five first questions pressed, the quiet card still offered buttons; with all pressed, they came back.
- **F3:** answers not on the first card (bank saved, sign in, contract dates, waiting time off) came first on the quiet card.
- **F4:** labels read "One way" / "Another way" and "Một cách" / "Cách khác".
- **Pay sentences against the records:** all four matched (22 Dec 2026; payslip December, Done; 15 Jan 2027;
  January to February 2027 left out, next contract 1 Mar 2027).
- **Stand-in:** DEMO Sam Standin standing in for DEMO Bao Boss; the approver answer named Sam.
- **Keyboard focus:** visible (2 px outline) on a question button (1440 VI). Not tabbed elsewhere.
- **Console:** no errors or warnings in the last pages read. Server log: 2 request errors (the copy's missing files), none from the Desk.

## Faults

| # | Severity | What happens | Steps |
|---|---|---|---|
| W1 | Low | The record picture can be covered by the screen's fixed search bar, so it shows the right record **without its name**. Never another record's name. | Desk on, People > Employees at 390. Scroll to the very end. DEMO Person 19's card is half under the search bar. Press its round button, answer, press "No", then "Raise a ticket": "The record" shows the search bar over the top of the card. Also seen for Bao Boss at the top, Contracts (Person 01 at the end) and at 1440 on the top visible row. |
| W2 | To confirm | Sometimes there is **no picture** on the card and none in the ticket. A press took 7 to 11 s, around the 8 s limit; on Approvals some took over 20 s. | Seen on first presses after a page load, the employee drawer on a phone and the approvals list. The computer was heavily loaded, so this may not happen on a normal machine or may be worse on a real phone. |
| W3 | Low, wording | With a stand-in today, "Why does this person's time off not go to somebody else?" says requests go "only to the people on their approval steps", although the stand-in (not on the steps) gets them. | Give the approver a stand-in for today, press that question on an employee. |

Also seen, not P8: in the whole-screen picture the words in the search box are drawn slightly high and cut at the top;
on a phone the screen name in PayAI's header is cut to "Em..." / "Co..."; in Vietnamese the Approvals screen itself keeps
some English ("The HR team", "Country of Work missing").

## Not seen
- A real AI model (the unsure card used a temporary local stand-in, now removed).
- Whether a stand-in can decide the request that was sent before the stand-in began (the card says only DEMO Bao Boss can).
- Sending a ticket, black-out, Escape, a full Tab order, a real phone, other browsers, another role than HR and payroll manager.

## Left on `pdesk_p8`
New demo data: DEMO Person 01-20 (contract and one unpaid time off request each), DEMO Dana Paid (ended contract, finished
December payslip), DEMO Nina Nextmonth, DEMO Gus Gap, user `p8sam` (DEMO Sam Standin). The stand-in AI connection and the
stand-in arrangement are deleted. `p8walk` is back in English with an unknown password. Server and stand-in stopped, page
closed, screenshots and password file deleted.
