# PAYAI CALM — the helper becomes one calm chat (program)

Owner request 2026-12-05: the PayAI / Guide helper is "feature rich but very chaotic … the pop-up gets split into
two, some functionality at the top and then Ask at the bottom". Chosen design (owner, 2026-12-05): **Option 1,
"One calm chat"** from `docs/design/payai-drawer-poc.html` (open it — it is clickable and it IS the visual spec).

Method: Fable designs each phase, an Opus agent builds + tests + self-reviews it in this worktree
(`gitlocal-worktrees/payaicalm`, branch `payai-calm`), Fable reads the report and ships. Agents never deploy.

## Owner decisions (binding, do not re-ask)
- D1 Option 1: one conversation, one scroll. No stacked Guide above the chat, no "ASK" bar.
- D2 A worded **"Screen guide"** pill stays in the helper's top bar at all times. Pressing it drops the guide for the
  current screen into the chat as a card.
- D3 "Screen guide" appears ONCE (the top pill + the first big choice of the opening card). It is NOT repeated in any
  suggestion row above the typing box.
- D4 Every feature that exists today is kept (see "Nothing is lost" table in the mock-up and P1 §1).
- D5 Lesson / coaching WORDING (simple words, examples, comprehensive but not verbose) is a separate, LATER body of
  work. Do not rewrite lesson text in this program beyond what a screen change forces.
- Standing: ONECHAT (one place to type, no tabs), PAYAI safety rules (plan first, typed word for decisions, no back
  door into Settings › Access, never by sudo), no voice consent card, concise screens (a tile = short title + one line
  of about 8 words), Lucide icons only, no emoji, no gradients, palette from `biz_theme` tokens (`#5A4BB0` primary).

## Design bar (verbatim, binding on every phase; score yourself against it in the report)
"extreme WOW, intuitive, out-of-this-world experience, best in class." Concretely: a **hero moment** (here: the
helper opens with ONE sentence about where you are, the ONE thing that needs you, and three clear choices; the guide
drops into the chat as a tidy card); **zero dead-ends** (every state — empty, loading, error, partial, huge — is
designed; a failure names its reason and next step; an EMPTY box is never drawn); **plain language** on every label;
**motion with purpose**; measured against the best consumer chat tools, not against the stock framework.
Concise rule: few words, one decision at a time, key facts kept.

## White-label rule (binding)
The word "Odoo" (or its branding) must never appear in anything a user can see: labels, tooltips, placeholders,
empty states, toasts, menu names, translations. Use "Payobook" or a neutral term. Technical identifiers, code
comments, logs and these docs are exempt.

## Phases
| Phase | What | State |
|---|---|---|
| P1 | Structure: header, one scroll, Screen guide / Fields / Right now as chat cards, opening card, lesson mode | handover written 2026-12-05 |
| P2 | Calm details: "Earlier" fold for history rows, suggestion row above the typing box, plan/receipt card polish, moved-screen choices, Learn lessons/tour text about the helper (EN + VI), close-out | to design after P1 report |
| Ship | Fable: bring onto `19.1`, `tools/release.sh`, live browser walk | after P2 (or after P1 if P1 stands alone cleanly) |

Docs in this folder: `P1_HANDOVER.md`, `P1_REPORT.md` (agent writes), `PAYAICALM_LEDGER.md` (gotchas; every
handover references it; add a row whenever a new trap is hit).
