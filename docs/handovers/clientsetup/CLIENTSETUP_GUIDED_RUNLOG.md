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

## Stage 2 — the LEAVE questions (owner go-ahead 24 December 2026; brief CLIENTSETUP_GUIDED_S2_HANDOVER.md)

Owner's order for the remaining groups (proposed 24 Dec, stage 2 approved): Leave → Who approves
what → Time and attendance → Pay → Company and people → Claims → the rest.

| Task | Who | Model, effort | When (Sydney, 24 Dec) | Checked how | Sent back |
|---|---|---|---|---|---|
| Facts study (18 questions vs real settings) | Claude | Opus 5.6, high | 00:15–00:22 | — | — |
| Task 1 packs, saving, retirement, migration | Codex (session 01a2a319…) | gpt-6.3-astra, high | 00:42–02:44 | Opus 5.6 high checker; local suite | Round 1, 8 items: build-up could start without the tick (LV-02 switch-on, LV-04, LV-07, LV-08); pay undo could leave a live kind undecided; undo moved the first month; stale default month; analyst read-only; own-words merge; two examples; test gaps |
| Task 2 client table, review, wording, vi/id | Codex (session 01a2a3e6…) | gpt-6.2-sol, medium | 04:15–05:50 | Opus 5.6 medium checker (all 8 earlier fixes confirmed; no must-fix) | Round 1, 11 items (shared-kind cell accepted on a crafted post, link to a Later question, missing pack notes in the review, sticky header under the page bar, vacuous test …) |
| Browser walk 1 | Claude | Sonnet, medium | 06:45–07:05 | Chrome, local copy cs_s2w (127.0.0.1:8581), 1920 px and a 386 px frame | Round 2, 12 display/wording items + 1 test |
| Browser walk 2 | Claude | Sonnet, medium | 07:57–08:10 | Chrome, same copy | all 13 fixed; 4 polish items → Codex |
| Polish check | Claude | Sonnet, low | ~08:30 | Chrome | 3 of 4 fixed; disabled-link colour fixed by the orchestrator (selector specificity) and confirmed in Chrome |
| Orchestrator fixes | Orchestrator | — | | one stale test assertion ('August 2099'); setup.scss disabled-link selector | — |

Results on the final code, rebased on origin/19.1 of 24 Dec:
- Local, fresh copy: pb_client_setup + biz_approval_workflow 302 tests, 0 failed, 0 errors.
- pb_leave_setup full suite: 157 tests, the same two failures as the base commit.
- Server clone (claude_clone from p0clone, 24 Dec): upgrade of the three modules clean in 2 min 5 s,
  0 ERROR/CRITICAL lines, versions 19.0.12.0.0 / 19.0.1.9.2 / 19.0.1.15.2, bundles build, all 15
  packs load and read their choices, 65 published routes validate. Clone removed by hand.

In: LV-01, 02, 03, 04, 05 (+06 waiting months, + run-out months), 07, 08, 10, 11, 13, 15.
Retired into another question: LV-06 → LV-05, LV-14 → AP-27, LV-18 → WF-05. Unchanged old-style:
LV-09, LV-12, LV-16 (no setting on a kind of leave to save into), LV-17 (a file).

Not done: signed-in browser walk on the server clone; Vietnamese and Indonesian screens opened in a
browser; "Later" items seen on screen (the demo company has kinds and approval paths); the
country-list save was seen, its undo does not exist by design. Open for the owner: carry-forward
limit, which days count, policy dates need new settings in Leave set-up / a leave-policy pack.

## Stage 3 — Who approves what (24–25 Dec 2026)

Route Fable + Codex. Owner go-ahead 24 Dec 1:44 pm ("yes start"); decisions D1–D8 in the S3 handover.

| Task | Who (model, effort) | When (Sydney) | Checked by | Sent back |
|---|---|---|---|---|
| Facts study of AP-01…AP-65 | Claude Opus, high | 24 Dec 1:46–1:55 pm | orchestrator read | – |
| Task 1: `approval_route` pack, connected filter, retirement, AP-35/AP-66 | Codex gpt-6.3-astra, high (session 01a2a649…) | 3:23–3:45 pm | Opus high ×2; local DB tests | 1: `_` shadowing (15 errors), 3 must-fix (limit units by request language, `%g`, undo with a missing holder) + 10; 2: money rule resolved holders in clean, answers of unconnected types vanished + 5 |
| Task 2: `approval_holders`, `approval_cover`, AP-20 → HI-01 | same session | 5:33–5:52 pm | Opus high; local DB tests | holders answer invalidated by other answers; money limit currency (pay run etc.) + 7 |
| Task 3: one-table client page, administrator review, translations | same session | 8:40–9:03 pm | Opus high ×2; Chrome walks ×3 (Sonnet medium) | check: own words not withdrawable, one stale line blocks the page, currency for loads/runonly/fnf, holders page unchanged submit; walk 1: 16 defects; check 2 + walk 2: person matcher, 7 small; final cover-date order |

Results: local `/pb_client_setup,/biz_approval_workflow` 408 tests, 0 failed (before the final rebase);
after rebasing onto origin/19.1 `46f7d6652` (two conflicts with main's per-route safeguards:
`engine._validate_definition_for_publish`, `leave_path_adapter._lp_facts` — both joined by hand),
wide run `/pb_client_setup,/biz_approval_workflow,/pb_approval_config,/pb_leave_setup` on the rebase
onto `4407facd2`: 778 tests, 10 failed = the 8 pb_approval_config and 2 pb_leave_setup failures the base
also has (verified on base for pb_approval_config: 8 of 199). The later rebase onto `46f7d6652` brought
only translation commits; no local rerun after it. Chrome walk 3: all retest items fixed, save / read
back / undo for a route, a holder and a cover, no console errors; admin review checked at 500 px, not
390 px. Server clone 25 Dec 4:45 am at `4753fb06a`: upgrade 2 min 8 s, 0 ERROR/CRITICAL in five logs,
versions pb_client_setup 19.0.13.2.3, pb_approval_config 19.0.1.18.5, pb_leave_setup 19.0.1.9.2,
biz_approval_workflow 19.0.1.15.2, pb_training 19.0.1.15.4, bundles build, 79 packs load and read
choices, 65 routes validate, 0 active crons, 0 mail servers; clone removed by hand.
Not seen: Vietnamese/Indonesian screens in a browser; a signed-in walk on the server clone.
Open: bulk save skips ticked rows by design; AR-05/AR-06 and WF-25 unchanged; pre-existing
pb_approval_config test failures (8) are not ours.
