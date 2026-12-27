# PAYAI DESK P8 — browser walk (27 Dec 2026, checker)

**Verdict: the P8 cards pass. One serious fault, on phones, in the card picture (file not changed by P8).**

Local copy `pdesk_p8` (jobs off, mail off), 127.0.0.1:8192, Chrome at 1440 x 900 and 390 x 844, sign-in `p8walk`
(HR and payroll manager, DEMO Builder Empty). The reported width was 1440 or 390 on each card read; no sideways scroll.

## Faults

| # | Severity | What happens | From P8? |
|---|---|---|---|
| F1 | **High** | At 390, the picture on the "Looking at" card can show **another person's** card, with that person's name and pay amount. The same picture is attached to a ticket raised from it. | No: `desk_pictures.js` is unchanged. Whether it is on the live sites was not checked. |
| F2 | Low | After all the ready-made questions have been pressed, the quiet card has **no question buttons**, only Raise a ticket and Close the Desk. The brief asked for up to 3. The builder says pressed questions are meant to go away. | Yes |
| F3 | Low | A healthy person has more true answers than the 5 buttons. "Time off waiting", "bank account saved", "contract dates" and sometimes "pay scheme" are never offered for DEMO Hana Healthy; only typing the exact words (or the AI) reaches them. | Yes |
| F4 | Low | Who approves time off: "What I found" shows two rows both called "Some kinds" ("DEMO Bao Boss", "Approved at once"). It reads oddly and does not say which is usual. | Yes |

### F1 steps
1. Width 390. Turn PayAI Desk on. Open People > Contracts (or Employees).
2. Scroll so DEMO Quinn Sample's card is in the middle of the screen (there is a card above it).
3. Press Quinn's round button.
4. The title says Quinn; the picture shows DEMO Hana Healthy's card (on Contracts and Employees, both seen).
5. Type anything, press Raise a ticket: picture "The record" is the same wrong crop (Hana, "₫1K", only Quinn's name line at the bottom).

It was right when the list was scrolled so the card sat at the bottom edge, and right at 1440 x 600 with the list scrolled.
The shift looks like about one card height.

## Results

"EN/VI" = English and Vietnamese. "All pressed" = every ready-made button on the card.

| Card | 1440 EN | 1440 VI | 390 EN | 390 VI |
|---|---|---|---|---|
| Ended-contract person (Quinn): card, all pressed | pass | pass | pass | pass (F1) |
| Healthy person (Hana): card, all pressed | pass | pass | pass | pass |
| No manager, no bank, no contract (Bao): all pressed | pass | pass | pass | pass |
| Contract running (Hana): all 3 pressed | pass | pass | pass | pass |
| Contract ended (Quinn): 1 question | pass | pass | pass | pass (F1) |
| Waiting time off (typed exact question) | pass | pass | pass | not typed |
| Pay scheme | pass | pass | pass | pass |
| Why time off does not go to somebody else | pass | pass | pass | pass |
| Quiet card: employee | pass | pass | pass | pass |
| Quiet card: contract | pass | pass | pass | pass |
| Quiet card: approval request | pass | pass | pass | pass |
| Quiet card: leave request (standard list) | pass | pass | **not reachable** | **not reachable** |
| Unsure card: employee, contract, approval | pass | pass | pass | pass |

- **Facts compared with the records:** contract dates (1 Jan 2026; ended 22 Dec 2026; no end date), manager, waiting-for,
  first day off (11 Jan 2027), scheme name, bank saved or not, login on or missing, "No payslip yet". All matched.
- **Text:** no raw codes, no "Odoo", no Desk text left in English in Vietnamese. "Unpaid · DEMO Hana Healthy" stays English
  in Vietnamese: it is the stored title of the request, shown the same way by the Approvals screen.
- **Set-up answer:** one soft sentence, "This needs a set-up change by the support team", Raise a ticket, Not now.
  No fix on screen, in the page, in the reply to `rpc_ask` (read in full, EN) or in the ticket form and its conversation.
- **Raise a ticket** (1440 EN from the set-up answer, 390 VI from a quiet card): the form opens filled in, with 2 pictures.
  No ticket was sent.
- **Contrast:** lowest on any card read 6.18 to 1.
- **Keyboard focus:** visible (2 px outline) on question buttons, Raise a ticket and Not now / "Để sau".
- **Console:** no script errors seen. The server log has missing-file errors for this copy's pictures and logo, and two
  errors at the sign-in page; none from the Desk.
- **What went to the stand-in AI** (22 calls): the person's name was replaced by `[person-1]`; no name, amount or leave
  reason found in the log.

## How the unsure card was reached
No code change. A temporary AI connection pointed at a small local stand-in on 127.0.0.1:8193 that answered "not sure"
when the question had "maybe" / "chắc". The connection and the stand-in were removed afterwards. **No real model was tried.**

## Seen, not caused by this work
- 390: the screen's own help tip ("Point to ⓘ …") lies over the top of the PayAI panel until "Got it" is pressed.
- 390: the standard time off screen shows cards only, with no round button.
- Contracts cards say "indefinite" in Vietnamese, and the reference reads "DEMO DEMO …" (demo data).

## Not seen
- A real AI model, so badly worded real questions were not matched by one.
- A payslip that exists (only "No payslip yet"); "ends soon"; a contract that is draft or cancelled; no pay scheme.
- Time off steps of more than one approver; an approver the asker may not read; another role than HR and payroll manager.
- Leave-request card at 390; ticket black-out; sending a ticket; Escape and a full Tab order; a real phone; other browsers.

## Left on `pdesk_p8`
Demo data added for the walk: pay scheme "DEMO Monthly staff" given to DEMO Hana Healthy (and it shows for the other two),
one unpaid time off request for Hana (11 Jan 2027, waiting for DEMO Bao Boss). Desk question history and counter grew.
`p8walk` has a new unknown password (set one before use); language is English.
