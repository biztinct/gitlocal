# CLIENTSETUP GUIDED — run log

Route: Fable + Codex (owner's choice, 22 December 2026). Stage 1; every answer waits as a draft.
Times are Sydney. Brief: CLIENTSETUP_GUIDED_S1_HANDOVER.md. Branch: parked/clientsetup-guided
(not on 19.1, not released).

| Task | Who | Model, effort | Start | Finish | Checked how | Sent back |
|---|---|---|---|---|---|---|
| Brief | Orchestrator | Claude Fable 5.2 | 22 Dec 20:05 | 20:17 | — | — |
| Task 1 packs and saving | Codex | gpt-6.3-astra, high | 22 Dec 20:18 | 20:40 | Opus 5.6 high checker; local suite | Round 1: payday example crash, 8 findings, 5 test gaps. Round 2: company route needs the engine's acknowledgement. Round 3 (23 Dec): shared leave kinds blocked a single-company save; test relied on demo data |
| Task 2 client screen | Codex | gpt-6.2-sol, medium | 23 Dec 07:08 | 07:22 | Opus 5.6 medium checker; local suite | 12 items (typed correction ignored, QWeb strings untranslatable, steering shown wrongly, locked view blank, suggestions/files dropped, SCSS unit error …) |
| Task 3 administrator screen, translations | Codex | gpt-6.2-sol, medium | 23 Dec 07:24 | 07:37 | Opus 5.6 medium checker; local suite | 9 items (silent failed batch save, missing engine warnings such as independence_off, example could write …) |
| Browser walk 1–2 | Claude | Sonnet 5.5, medium | 23 Dec 08:27 | 09:16 | Chrome, local copy cs_g1, 1440 px and 500 px | 15 + 3 + 5 screen items to Codex (sol, medium) |
| Orchestrator fixes | Orchestrator | — | 23 Dec | | review.py `self.sudo().env`; two test assertions read the screen title at run time | — |

Results on the final code (fresh local copy cs_g2, 23 Dec 09:56): pb_client_setup 152 tests,
0 failed; biz_approval_workflow 147 tests, 0 failed (run 09:50, same code apart from two test
lines). pb_leave_setup full suite last run on Task 1 code only: 191 of 193, the two failures
(TestPortalHttp.test_p4_the_page, TestStarters.test_r2_nothing_on_install) also fail on the base
commit on a populated copy.

Touches outside pb_client_setup: pb_leave_setup (example can run on unsaved steps; `_lp_facts`
takes long_days), biz_approval_workflow (publish validation and coverage scan extracted so a
proposed definition can be validated without a draft; behaviour for existing callers unchanged).

Open:
- Not run: pb_leave_setup full suite on the final code; server clone check (required: risky —
  touches the approval engine used by every client); true 390 px phone width (browser stopped at
  500 px); Vietnamese and Indonesian screens were not opened in a browser.
- Seen saved on screen: shifts only. Payday, lateness and leave were held back on the demo company
  (no draft pay scheme; several rule sets; no company route) — covered by tests only.
- The guided screens show only before go-live (existing rule).
- Owner decisions: see the orchestrator's report of 23 December.
