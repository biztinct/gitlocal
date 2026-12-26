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

## Second walk (26 Dec 2026, after Fix round 2)

**Verdict: FIX FIRST** — one layout fault on phones. The five faults from the first walk are fixed.

`pdesk_p7` (jobs off, mail server off), `pb_payai_desk` upgraded first, 127.0.0.1:8711, Chrome at 1,440, 1,280 and 390. Contract
Expand was walked on a temporary copy with `pb_form_studio_contracts` installed (copy deleted). No ticket was sent.

### Faults
| # | Severity | What happens | Numbers |
|---|---|---|---|
| M1 | Medium | Probation board at 390: the round button is off the screen on every card. The cards are already too wide with the Desk off; the button sits at their right edge. | screen 390; button at 446–478; card 399 wide in a 278 column (373 with the Desk off); 7 of 7 cards |
| L1 | Low | Employee drawer at 390: the button pushes the close X down to a second line (contract drawer keeps X on top). | X top 68 with Desk off, 114 with Desk on |
| L2 | Low | Employee and contract page at 390: the small picture shows the name, but the photo is cut off and the text wraps word by word. | card 278 × 150 |
| L3 | Low | The small picture for a wide list card (not a drawer or page) is an unreadable thin strip. | 948 px card shown at about 363 px |

### Results
| Check | Result |
|---|---|
| Button over text or control: People (60), Contracts (20, To check 12), Lifecycle (1), Probation (7) at 1,440 and 1,280, docked and not | 0 overlaps; least free space 9 px; no sideways spill |
| Same at 390 | 0 overlaps on their own cards; **M1** on Probation |
| Tidiness | One card width and left edge per list (Probation two columns when undocked). Docked, long job lines end in "…" (People). |
| Desk off | Contracts cards 70 px (docked and not), People 70 px at 390 |
| Employee and contract drawers, normal and expanded, docked, 1,440 and 1,280 | Left edge 0 or more, right edge at PayAI (1,020 / 860); header buttons and X reachable; nothing cut |
| Escape | PayAI closes first, drawer stays |
| Ready question → unrelated typed → ticket | "No clear reason yet." No earlier answer under "found" |
| Real answer → ticket | Shows "This person has no manager saved." |
| Card picture: drawers, expanded drawers, pages at 1,440; drawers at 390 | Readable |
| Vietnamese: one employee, one contract card | No English from this feature |
| Approvals (60 cards) at 1,440, docked, 390 | 0 overlaps; card and answer work |
| Console | No script errors. Only 500s for the logo/favicon missing from this copy |

### Seen, not caused by this work
390: Probation cards wider than the screen; the contract drawer's "History" tab runs past the right edge (also with the Desk off).

### Not tested
Contract drawer Expand at 390; Lifecycle and Probation drawers; Escape on those; HR-officer sign-in; dark mode; a real phone;
other browsers; a real AI model; sending a ticket.
