# PAYAI DESK — ask "why?" about a record, fix it yourself, ticket only as the last step (program)

Owner request 2026-12-22. Two parts: (1) the PayAI **Screen guide** is still chaotic, make it calm; (2) a new
feature **PayAI Desk**: the user points at a record, asks why something is wrong, PayAI reads that record, gives
the reason, the fix and an access-checked way to the fix; if still unsolved, the Helpdesk **Add Ticket** pop-up
opens already filled in. Visual spec: `docs/design/payai-desk-poc.html` (open it, it is clickable, it IS the spec).
Owner said "Ok Implement it" 2026-12-22 19:30 Sydney.

Method: Fable designs each phase and writes the handover; an Opus agent builds + tests in this worktree
(`gitlocal-worktrees/payaidesk`, branch `payai-desk`, base 9a9696f3f); a NEW Opus agent checks; Fable ships.
Agents never commit, push, deploy or start other agents.

## Owner decisions (binding, do not re-ask)
- D1 Route Fable + Claude. PayAI Desk is for **back-office staff only** (internal users), never portal employees.
- D2 The Desk is OFF until the user turns on the **PayAI Desk** switch in the top bar. Off = the screens are exactly
  as today. The choice is remembered per user.
- D3 No hover pop-up. With the Desk on, each record row carries a small round Desk button (label on hover/focus).
- D4 Access-based: PayAI reads only what the signed-in user may read (never sudo), and offers "Take me there" only
  where that user may open the screen. Otherwise it offers **Send this to an administrator**.
- D5 Ticket pictures are sent **as seen** (no automatic hiding or blurring). Each picture has **Black out an area**
  (drag to hide, Undo, Clear all, Done) and Remove. Several pictures per ticket.
- D6 Models: everyday model Luna (gpt-6-luna); hard cases step up ONCE to a stronger model; "I am not sure" is a
  valid answer that leads to the ticket. A per-person monthly question limit (default 100) and a usage counter.
- D7 (owner, 22 Dec 2026, after P2 was built — OVERRIDES D4 and anything in the mock-up that shows a fix):
  **the user is never shown the solution to a set-up problem and is never taken to a settings screen.** PayAI may
  answer safe questions on screen (how something works, what a status means, who it is waiting for, who approved
  it). When the cause needs a setting or set-up change, PayAI shows the REASON ONLY, in one soft sentence with no
  fix and no detailed facts, and offers a ticket. The solution PayAI worked out goes into the ticket, hidden from
  the user. Details in `CHANGE_D7.md`.
- D8 The hidden solution is visible to **Payobook support only** (the support inbox). Not to the person who raised
  the ticket, not to the client company's HR lead or administrator.
- D9 **Same for everyone**: even a user who is allowed to make the change gets the reason and the ticket, never
  the fix on screen.
- D11 (owner, 26 Dec 2026): an everyday detail missing on a person's own record (bank account, pay scheme, contract…)
  is NAMED on screen, without how or where to fix it. Real settings and access rights keep D7. Details in `P7_HANDOVER.md`.
- Standing: ONECHAT (one place to type), PAYAI DOES IT safety (plan first, user's yes before any change, no back
  door into Settings › Access, never by sudo), PAYAI CALM decisions D1–D5, concise screens, Lucide icons only, no
  emoji, no gradients, `#5A4BB0` primary with ONE solid primary button in view, plain very easy English.

## Design bar (verbatim, binding on every phase; score yourself against it in the report)
"extreme WOW, intuitive, out-of-this-world experience, best in class." Concretely: a **hero moment** (here: you
press the Desk button on a row and within seconds read ONE sentence that says why, with the proof and a button
that lands on the exact box to change); **zero dead-ends** (every state — empty, loading, error, no access, over
the monthly limit, AI switched off, not sure — is designed and names its next step); **plain language** on every
label; **motion with purpose**; measured against the best consumer tools, not against the stock framework.
Concise rule: few words, one decision at a time, key facts kept.

## White-label rule (binding)
The word "Odoo" (or its branding) must never appear in anything a user can see: labels, tooltips, placeholders,
empty states, toasts, menu names, emails, translations. Use "Payobook" or a neutral term. Technical identifiers,
code comments, logs and these docs are exempt.

## Shared product rule (binding)
Screens must work for every tenant. No customer name, customer data or project note in labels, help or examples.

## Phases
| Phase | What | State |
|---|---|---|
| P1 | Calmer Screen guide (pb_learn) | |
| P2 | Desk server: record context, checks (approvals pack), answer contract, usage counter + limit, model settings, step-up | |
| P3 | Desk on screen: switch, row buttons, cards, Take me there + spotlight, Send to an administrator, check again | |
| P4 | Ticket hand-over: Add Ticket pre-filled, several pictures, Black out an area, conversation, support view | |
| P5 | Lessons + VI wording, server clone check, release (Fable) | |

Docs in this folder: `Pn_HANDOVER.md`, `Pn_REPORT.md` (agent writes), `PAYAIDESK_LEDGER.md` (facts + traps; every
handover references it; add a row whenever a new trap is hit), `RUNLOG.md`.
