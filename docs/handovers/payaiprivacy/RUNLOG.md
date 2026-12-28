# PAYAIPRIVACY — run log

Goal (owner, 29 Dec 2026): close the privacy gaps in PayAI before any accounting (revenue) figure
is added to it. Route chosen by the owner: Fable + Claude; the orchestrator writes the fix
(security stays with it). Scope: access gaps now; answer-changing gaps go back to the owner as
choices. Release: ask the owner when ready. Times are Sydney.

| # | Task | Who | Model, effort | Start | End | Checked how | Sent back |
|---|---|---|---|---|---|---|---|
| 1 | Read-only audit of PayAI, 8 areas (rules, data query, browser-callable methods, command path, employee pages, routes and files, provider and logs, payroll base rules) | workflow `payai-privacy-audit`, 8 finders | Sonnet, medium | 29 Dec 02:55 | 04:17 | each area's findings adversarially verified (row 2) | — |
| 2 | Adversarial verification of row 1, one verifier per area | 8 verifiers, new agents | Opus, high | (same run) | 04:17 | verdict per finding with file and line; orchestrator read every in-scope verdict | — |
| 3 | Completeness critic, then a second sweep of 6 areas it named (OCR job, "who sees what", Explorer facts, legacy payroll routes, helper lists, tests that prove nothing) + verification | 1 critic (Opus high), 6 finders (Sonnet medium), 6 verifiers (Opus high) | as stated | (same run) | 04:17 | 163 findings in all: 107 confirmed, 7 unsure, 49 not yet verified | — |
| 4 | Verification of the 29 not-yet-verified findings outside PayAI, 5 batches | workflow `payai-privacy-verify-extras`, new agents | Opus, high | 04:25 | 05:46 | 27 confirmed, 2 unsure, 0 refuted | — |
| 5 | The fix (PayAI modules), tests first where the shape allowed | orchestrator | Fable 5.2 | 04:30 | 06:20 | local test database `pp_t` (copy of the demo world, 4 companies, payslips in 2): 16 of 17 new tests green, the 17th (generated report) failed only because its rule was added mid-run — which is the proof the platform puts no creator limit on a temporary record | — |
| 6 | Attack on the fix: 5 lenses (chats; boards and alerts; key and reach; requests and callers; upgrade and tests), each finding then attacked by a second new agent | workflow `payai-privacy-attack`, 10 agents | Opus, high | 06:25 | 07:05 | 41 findings: 40 confirmed, 1 refuted; orchestrator read every one | sent back to the orchestrator once (round 1) |
| 7 | Round-1 fixes (LEDGER E, R1–R17) | orchestrator | Fable 5.2 | 06:35 | 07:35 | fresh copy of the baseline database (true upgrade path: records deleted, upgrade step for old alerts) | — |
| 8 | Second attack, same five lenses re-aimed at the repairs, each finding attacked by a second new agent | workflow `payai-privacy-attack-2`, 10 agents | Opus, high | 07:45 | 07:55 | 26 findings: 25 confirmed, 1 refuted; orchestrator read every one | sent back once more (round 2, the last allowed) |
| 9 | Round-2 fixes (LEDGER E, S1–S10) | orchestrator | Fable 5.2 | 07:55 | 08:15 | see row 10 | — |
| 10 | Full local test run on a fresh copy of the baseline database (true upgrade path, seven modules upgraded, 20 test tags) and the same run on untouched `origin/19.1` (8b0fd4293) for comparison | orchestrator | Fable 5.2 | 08:20 | 09:59 | fix: 2,017 tests, 87 not passing; untouched: 1,791 tests, 101 not passing. By test name, the only ones not passing with the fix and passing without: `test_11b` (a leftover line of the orchestrator's own round-2 edit in `payroll_ai_report.py`, removed, re-run green) and five `pb_settings` static tests that fail identically on a separate untouched run of those four classes (5 of 20). The 17 new privacy tests present in the untouched tree all fail there (red) and pass with the fix (green). Three older one-chat tests error only on the untouched run | — |
| 11 | New privacy tests alone after the last edits (30 tests: 23 insights, 6 actions, 1 audit export) | orchestrator | Fable 5.2 | 09:05 | 09:11 | 30 of 30 green, none skipped; one test that could quietly skip its pay-scheme step was tightened (it now always creates the scheme) | — |
| 12 | Chrome walk on the local copy as four made-up people (PayAI chat, Chat History, Dashboard, alerts, Pay runs, Settings › AI providers, Audit console; desktop and phone width) | 1 walker, new agent | Sonnet, medium | 09:15 | 09:26 | own chats, boards and alerts only (PayAI Manager included); direct reads of other people's rows refused; another company's run refused through the Runs screen call with the plain sentence; another company's AI connection shown without buttons and with the new sentence; key never shown; no "Odoo" in visible text. Observations outside this change are kept with the private open list. Screenshots removed; local service stopped | — |

Live facts read (read-only, 29 Dec): `base.group_user` implies the PayAI role on five sites and not
on payobook (so an upgrade does not re-add it there: finding 40/162 refuted by the live state);
payobook has 5 companies and payslips in 2, rize 2 companies (1 inactive); no shared or planted
dashboards anywhere; most stored alerts have no company (payobook 73 of 73, rize 36 of 42,
sudima 10 of 13) — these stop being readable with this change.

Open gaps (answer-changing choices and gaps outside PayAI) are deliberately NOT in this
repository: it is public. Findings ledger: `LEDGER.md` in this folder.
