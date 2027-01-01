# PAYAI REPORTS — run log

Goal (owner, 29 Dec 2026): PayAI makes professional reports inside Payobook — live report page
beside the chat, premium charts, pivot table, one-page summary, downloads as PDF, Excel, Word and
slides; the AI never types a number; the document maker is self-contained. Route chosen by the
owner: Fable + Codex. Release: ask the owner. Times are Sydney.

| # | Task | Who | Model, effort | Start | End | Checked how | Sent back |
|---|---|---|---|---|---|---|---|
| 1 | Map of today's PayAI chat, charts, report wizard and libraries (read-only) | Explore agent | Haiku 5.5, low | 29 Dec 15:47 | 15:48 | orchestrator read the key files named | — |
| 2 | Design, facts and R1 brief | orchestrator | Fable 5.2 | 19:25 | 19:50 | — | — |
| 3 | R1 kit core (contract, charts, HTML, PDF, jobs) | Codex worker | gpt-6.3-astra, high | 19:50 | | | |
| 4 | 29 Dec | R1 kit core (HTML, PDF, 15 charts, jobs) | Codex gpt-6.3-astra high | Opus 5.5 high checker; 2 fix rounds (`R1_ROUND1_FIXES.md`, `R1_ROUND2_POLISH.md`) | accepted, commit 196bb79c9; look items parked in `POLISH_LATER.md` |
| 5 | 29 Dec | R2 Excel, Word, slides | Codex gpt-6.3-astra high (first launch hung on stdin: orchestrator's mistake, relaunched) | Opus high checker: no access fault; S1–S6 + minors | round 1 sent (`R2_ROUND1_FIXES.md`) |
| 6 | 29 Dec | R3 measures, plan check, figure engine | Codex gpt-6.3-astra high | Opus high attacker; 1 fix round (`R3_ROUND1_FIXES.md`); access kernel hardened by the orchestrator | accepted, commit db7869ddc |
| 7 | 29 Dec | R4 access kernel, no-AI planner, AI plan + wording, report store, log | orchestrator (security-sensitive) | Codex gpt-6.3-astra high read-only: 3 blockers (stored figures after access loss; number words; detail sent to the AI), 3 should-fix | fixed by the orchestrator: access mark + no direct row access + file guard, wide number-word list, names/ids/single-group pay kept home, planner faults; 136 offline + 41 database tests pass. Residual, by design: the wording check is a list, not a proof — an unusual way to write a quantity in words could pass; digits cannot. |

## R6 — "Explain this report" (1 Jan 2027, Sydney)

Owner decisions (1 Jan, in chat and on a card): full figures of every group go to the AI; employee
and company names go under stand-ins and are put back on the server; a switch per company; after
release ON for payobook, rize and boustead, OFF elsewhere. Route unchanged: Fable + Codex.

| # | Task | Who (model, effort) | Start–end | Checked by | Result |
|---|---|---|---|---|---|
| 1 | Server side: what leaves, answer check, fill-back, access, switch field, routing, tests (`reports/insights.py`, `report_planner.explain`, `report_store._explain`) — kept by the orchestrator: a subtle mistake here sends names out | Fable 5.2 (orchestrator) | 3:38–4:34 pm | gpt-6.3-astra high, read-only, four rounds (brief kept privately) | Four rounds of findings; every closable point closed with a test; the rest recorded privately |
| 2 | Screen: button, first chip, insights panel, typed request, settings switch, vi + id wording, tests (R6_EXPLAIN_SCREEN.md) | Codex gpt-6.2-sol medium | 3:44–3:51 pm | Opus 5.5 medium (new agent) | FAIL: settings patch on the wrong template (would break the AI providers panel); switch saved per connection |
| 3 | Round 1 fixes (R6_ROUND1_FIXES.md) | same Codex session | 4:05–4:14 pm | Opus 5.5 medium (new agent) | Six fixes done; one stale translation msgid (fixed by the orchestrator, one line) |
| 4 | Prompt trial on two stand-in models (made-up figures) | Sonnet 5.5 low, Haiku 5.5 low | 4:20–4:30 pm | offline check script | Stronger model 8 of 8 sentences kept; weaker 4 of 8 |
| 5 | Browser walk on the local copy with a stand-in AI service | Sonnet 5.5 medium | 4:31 pm– | — | see below |

Local tests: 61 Odoo tests (`/pb_payai_reports`), 0 failed; node screen tests pass.

Known limits are kept in the orchestrator's private notes, not in this public repository.
