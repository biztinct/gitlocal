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

## Stage 1b — owner decisions of 23 December 2026 (brief: CLIENTSETUP_GUIDED_S1B_HANDOVER.md)

Owner agreed: (1) the administrator may switch on "Use approval paths" from the draft with a tick;
(2) payday keeps its save rule and is asked only after pay set-up has started; (3) server clone
check now, release only on the owner's word.

| Task | Who | Model, effort | When (Sydney, 23 Dec) | Checked how | Sent back |
|---|---|---|---|---|---|
| B1 + B2 build | Codex (resumed Task 1 session) | gpt-6.3-astra, high | 12:17–12:28 | Opus 5.6 high checker; local suite | Round 1: shared kind changes a neighbour not on paths (must-fix), payday turned "Later" after scheme activation, check examples, workbook, created path left by undo, 2 test errors. Round 2: undo left a shared kind's approval setting changed, neighbour on paths without a main row, sign-off with only deferred checks, removed payday question |
| Browser walk 3 | Claude | Sonnet, medium | 13:28–13:35 | Chrome, local copy cs_g1 | No undo when the company had no leave route; untitled card; stale "What the client said" → Codex |
| Undo check | Claude | Opus 5.6, medium | 13:53 | code read | Undo while leave sent since the save is waiting → orchestrator fix (refuse undo, one string, one test) |
| Browser walk 4 | Claude | Sonnet, medium | 13:50–13:56 | Chrome, local copy cs_g1 | none: tick, save, read back, undo, save, undo, save all pass |
| Orchestrator fixes | Orchestrator | — | | two tests activate the scheme under the SCHEME_APPLY context; undo refusal above | — |

Results on the final code, rebased on origin/19.1 1c0ab17cc (commit 84ba23e89 + this log):
- Local, fresh copy: pb_client_setup + biz_approval_workflow 269 tests, 0 failed, 0 errors.
- pb_leave_setup full suite (stage 1 code; the module is unchanged in 1b): 157 tests, the same two
  failures as on the base commit (TestPortalHttp.test_p4_the_page, TestStarters.test_r2_nothing_on_install).
- Server clone (claude_clone from p0clone, 23 Dec 02:49–02:55 UTC): upgrade of pb_client_setup,
  pb_leave_setup, biz_approval_workflow clean in 2 min 5 s, 0 ERROR/CRITICAL lines in all four logs,
  versions 19.0.11.1.0 / 19.0.1.9.1 / 19.0.1.15.2, backend and frontend bundles build, four packs
  load, the extracted engine helpers accept all 65 published routes. Clone removed by hand (the
  cleanup tool refused because of an older registry record; registry left untouched).

Not done: signed-in browser walk on the server clone (no test login there); true 390 px width;
Vietnamese and Indonesian screens opened in a browser. Payday and lateness saves seen in tests only.
Notes kept from the checks (not fixed): the HR lead role filled by the switch-on stays after undo;
client's own words are hidden when any already-set part of the answer changes; Leave set-up's own
preview wording ("Nobody notices a difference") is shown unchanged in the tick.
