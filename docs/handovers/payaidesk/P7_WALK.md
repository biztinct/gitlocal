# PAYAI DESK P7 — browser walk (26 Dec 2026)

**Verdict: FIX FIRST** (two layout faults made by this work).

Local copy `pdesk_p7` (jobs off, no mail server), `pb_payai_desk` upgraded first, Chrome at 1,440 × 900 and 390 × 844. Server
stopped, screenshots deleted, database kept. One ticket (#1) was sent on the copy. The walk left the two test sign-ins with new
random passwords and English as their language.

## Faults

| # | Severity | What happens | Where to look |
|---|---|---|---|
| H1 | High | Employee drawer after **Expand**, PayAI docked at 1,440: the drawer stays 1,280 wide and moves left by 420, so 260 px go off the screen. The name, photo and first tabs cannot be seen. | `desk.scss` about line 172, `.pev-drawer { right: dock }` against `.pb-workspace-expanded` |
| H2 | High | Contracts board at 1,440 with PayAI docked: the round button sits on the pay amount or "MONTHLY" on 11 of 20 cards. Undocked: 0 of 20. | `desk.scss` `pdesk-inside` |
| M1 | Medium | Contracts board at 390: the button covers the end date on 20 of 20 cards. (These cards already hide the name on a phone.) | same |
| L1 | Low | A ticket raised after an unrelated question ("leave days") shows the earlier answer ("no bank account") under "PayAI Desk found". | ticket prefill |
| L2 | Low | The small picture on PayAI's card is nearly blank for the expanded drawer, and a zoomed corner for a page at 390. | card picture |

## Walk

| Record | Width, language | What was seen | Result |
|---|---|---|---|
| People cards (60 shown) | 1440 EN | One button each, over no control; amber dots with a true reason | Pass |
| DEMO Nobody Yet, card | 1440 EN | Questions: missing from pay run, bank, sign-in; typed "who approves" gives "no manager saved"; "No" offers a ticket | Pass |
| Same, drawer and page | 1440, 390 EN | One button beside the other header buttons; answers right | Pass (Expand: **H1**) |
| Dewi Anggraini, failed change | 1440, 390 EN; 1440 VI | "A change for this person could not be made yet. This needs a set-up change by the support team." and Raise a ticket. No reason, steps or setting names. The ticket page shows no fix | Pass |
| Contracts cards | 1440, 390 EN; VI | One button each; dots on the draft that overlaps and on Dewi | **H2**, **M1** |
| DEMO P7 draft, drawer and page | 1440 EN, VI; 390 drawer | "Another contract for the same dates" with its dates; "still a draft" | Pass |
| Adika Nadhif, ends 20 Jan 2027 | 1440 card, 390 page | "Ends soon, on Wed 20 Jan 2027", 25 days | Pass |
| Lifecycle and Probation cards and drawers | 1440, 390 EN; 1440 VI | One button each, nothing covered; answers right | Pass |
| Escape | 1440 | Employee and contract drawers: PayAI closes first, then the drawer. Probation: PayAI closes, drawer stays (it never had Escape) | Pass |
| Desk off | 1440 | No buttons or dots; PayAI's stacking mark removed; contract drawer lies over PayAI as before | Pass |
| Raise a ticket from Dewi's drawer | 1440 EN | Picture holds the whole drawer; black-out works; question, finding and record filled in; sent | Pass |
| Unrelated typed questions (leave days, weather) | EN, VI | "I have no answer for that here…" | Pass |
| HR officer only | 1440 EN | Buttons and bank answer work on the cards shown. Typed pay, pay-run and contract questions get "no answer". Contracts has no buttons. Nothing about pay | Pass for the Desk (see below) |
| Approvals | 1440 EN | Buttons, dots and "why can I not approve" work | Pass |
| Time off | 1440 EN | Screen loads; it has no Desk buttons (module unchanged) | Pass, limited |
| Vietnamese | 1440; 390 contract drawer | No English left from this feature (record data, "PayAI Desk" and the screens' own chips such as "No Contract" aside) | Pass |

Across the screens: PayAI's text contrast at least 4.93:1; keyboard focus visible on the round button and the question buttons;
no text cut off inside PayAI; "Odoo" not found in visible text; no answer said how or where to fix anything. Console: only a
missing logo and favicon on this copy and one component warning, plus the HR-officer errors below.

## Seen, not caused by this work (no server code of these screens changed)

- HR officer only: the employee drawer and page say "Could not load this employee", the Employees board shows 2 of 705 cards,
  and Contracts logs load errors (no right to read contracts). Not compared against the base code.
- 390: names are missing on People and Contracts cards; the employee page scrolls sideways (same with the Desk off).
- 1,440 with PayAI docked and the Desk off: names are missing on Contracts cards.

## Not tested

- No records for: cancelled or ended contract, missing details, cannot-edit, change waiting or scheduled.
- A leave record row: the standard leave list showed only made-up example rows.
- Escape on the Lifecycle drawer and at 390; a full Tab order; a real phone; other browsers; a real AI model.
- Black-out and whole-picture check only for the employee drawer.
