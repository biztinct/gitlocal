# PLAINWORDS — P2b report (an Example in lessons and answers, the first plain rewrites, the translation export)

Branch `plainwords-text`, worktree `gitlocal-worktrees/plainwords-text`, base `ceae2804d` (P2b handover;
`origin/19.1` = `60ffe0885`, what the live server runs). Built, tested and walked by Opus 2026-12-06.
Not pushed, not deployed, no manifest version bumps, no rebase. English only: no Vietnamese written or changed.

## 1. Scope

| Item | Result | Notes |
|---|---|---|
| S1 Example on a lesson step | done | New optional step key `eg`, also allowed in country `variants`. Spelling: `eg: B("…")` (one argument = English only). `gen_learn_data.english_only_problems` refuses an English-only `B("…")` anywhere that is not an Example, and refuses an Example with empty English (exit 12). An Example ships as `{en, vi: ""}` (`Bi.eg`), is never counted as untranslated, and the player / server fall back to the English (`tx`, `_one`). The language gate (jargon) measures an Example's English. Drawn by `linesHTML` (shared by the drawer's lesson card, the Learn page's practice copy and the walkthrough card) after "It affects", before "Press". |
| S2 Field steps speak tone B | done | `fill_field_steps`: a field with `plain` → "It means" = the first PARAGRAPH of plain, `eg` = the field's example (both languages; `export_manifests` now passes `plain` / `example`). No plain → old behaviour. `uses` / `affects` unchanged. Authored `means` or `eg` on a field step is refused. 48 steps across all lessons now show an Example (most of them field steps). |
| S3 Example block in an answer | done | `{ k: "eg", v: B("…") }`; generator, `coach._blockHTML` (one renderer for both streams: the drawer's own stream and the PayAI chat's `helperTurn` → `helper.turnHTML`), escaped; not read aloud (see §2). Server passes the kind through untouched. |
| S4 Rewrites, English tone B | done | Lessons **L2** (payruns) and **L1** (runpayroll), with quizzes; **24 answers** (§4). Every step of L1 and L2 has an Example; 23 of the 24 answers have an Example block (bhxh already carries its worked example and calc table). |
| S5 PayAI style | done | `PLAIN_ANSWER_RULES` added to both answer prompts, before ABOUT YOURSELF (identity rules still last and still override; Vietnamese line still appended after). |
| S6 Translation tools | done | `tools/export_for_translation.py`, `tools/apply_translation.py`, round-trip test; `to_translate.json` = **702 rows** (§7). |

## 2. Deviations (smallest sensible, with reasons)

1. **Box class.** The handover says `.lrn-eg`; P1's amber box is `.lrn-fc-eg` (+ `.lrn-fc-egp`). Reused that exact markup through one
   helper, `runtime.egHTML` (runtime is the one module every node suite loads for real; coach is loaded with `lesson_panel` stubbed in
   the PayAI suites, C16). Only spacing rules were added (`.lrn-lp-eg`, `.lrn-cblock-eg`).
2. **Valid list markup.** A `<dl>` may only hold term / detail groups, so `linesHTML` closes the list before the box and opens a second
   one for "Press". With no Example the markup is byte-for-byte what it was.
3. **Field steps keep the field's text.** L2 steps 2 and 5 are field steps: their "It means" and Example come from the field (the
   approved P1 tone-B text), not from the sample's step text. The sample's step sentences went into `look`.
4. **No new non-Example lines.** A new line other than an Example would need Vietnamese, which this phase may not write. So new
   sentences were folded into existing keys / blocks (e.g. whoapproves' "full list … Approval Matrix" joins its paragraph;
   stuckwaiting's "if that person is away" paragraph became its steps). No key or block was added except `eg`.
5. **Long sentences from the field's own text.** Three manifest sentences now reach lessons and are over 28 words
   (`L4.s7.eg`, `L11.s3.means`, `sc_payslips.breakdown.eg`, all P2a field text). The length rule warns on manifest-derived lines
   instead of failing (D3: a sentence may be long if it carries one idea); banned words still fail.
6. **Truth gate compound.** The treatment field's own Vietnamese example says "Tổng phụ cấp" (the allowances' total), which the
   retired-label lint read as the retired column "Tổng phụ" once field steps showed it. Added `NOT_RETIRED = {'vi': ('Tổng phụ cấp',)}`
   in `guide_truth.py` (no Vietnamese written). Offline gate back to its base 13.
7. **Corrections to the approved sample text** (truth first; the meaning is kept, quotes changed to the screen's real words):
   the This month sentence reads "1 is waiting for a sign-off" (not "1 waiting for approval"); a waiting card shows
   "Sign-off 2 of 3 · HR lead review" and, on its own line, "With Đặng Thu Hà"; a sent-back card has no "Sent back" badge but a line
   "Sent back by Lan: "…""; "after a pay run is Done you cannot change it" → "once anyone has been paid" (a Done, unpaid run can be set
   back to draft); "Pay & Deliver … pays the staff" → "opens the screen where the money is sent and the payslips go out"; PayAI's
   plan shows Run / Figures / who checks first, not one dotted line.
8. **L1 step 5 re-pointed.** On all five databases `pb_payroll_templates` removes "What should these values do?" and its anchor
   `pw-paymode`. The step now points at `pw-paydata` and teaches "Compute now. Choose what to keep afterwards." + Review input changes.
9. **The Example is not read aloud.** Answers read after a spoken question skip it, as they skip the calc table (owner decision Q2:
   worked figures stay on screen).
10. **Answers with `screens: "*"`** (whatpage, whatnext, fixerror, practice, compliance, howrun, firstday) were not rewritten: they belong
    to every station. Left for the writers / Fable.
11. **Labels reworded** (jargon): reject, checkfinal, affectrun, whichlane, variance. Match phrases untouched.
12. **Anchor registry**: `pw-paydata` lost its `reserved` flag (L1 step 5 now teaches it; `TestAnchorRegistry.test_08` requires
    the flag to come off when content arrives).
13. **Commit trailer**: `Co-Authored-By: Claude Opus 5.5` (the model that wrote them, as on the P1 / P2a commits), not "Fable 5.2".

## 3. Tests

### 3a. Local (node 24, python 3.14) — before = base `ceae2804d`, after = this branch

| Suite | Before | After |
|---|---|---|
| `pb_learn/tests/js/plainwords_p2b.test.mjs` (new, T3) | crashes on base (`egHTML` missing) | **29 / 0** |
| `docs/tutorial_poc/author/tools/test_plainwords_p2b.py` (new, T1 T2 T4) | crashes on base (`english_only_problems` missing) | **0 failed** (36 checks) |
| `docs/handovers/plainwords/tools/test_translation_tools.py` (new, T6) | tools absent | **0 failed** (19 checks) |
| `pb_payroll_ai_insights/tests/test_plainwords_prompt.py` (new, T5) | import fails on base (`PLAIN_ANSWER_RULES`) | 4 / 4 on the clone |
| `test_step_shape.py` | 0 failed | 0 failed (1 case changed, see below) |
| calm / calm2 / field_help / guide_panel / lesson_panel / library | 95 / 109 / 145 / 127 / 118 / 107, 0 failed | same |
| PayAI client_fix / gaps_doors / oc2 / oc3 / rich | 67·1 failed / 10 / 167 / 266 / 90 | same (the known `arrivalSuite crashed`) |
| `gen_learn_data.py --check` | clean | clean; `pb_learn/i18n/vi_VN.po` unchanged |
| `truth_offline.py` | 13 errors | **13** (identical list) |
| `check_contract.py` | 3 failed checks | same 3 (anchor-lint 353 → 354 referenced) |
| `test_scenario_rules.py` | 20 refusals + 1 acceptance | same |

Old assertion changed: `test_step_shape.py` "a field step means = the field help, first sentence" → "the field's plain words,
first paragraph" (S2 changes exactly that).

### 3b. On a throwaway clone (server `Payobook19v2`)

Clone `pwtext_p2b`: `pg_dump payobook --exclude-table-data=hr_payslip_line` into a TEMPLATE database (not listed, so the live job
runner never touches it); jobs, mail and the AI connection off and every `*api_key*` blank before odoo-bin ran (checked
0 / 0 / 0 / 0; employees 4,585 = live; Guide switch True). Staged from `git archive` (base `ceae2804d` and branch): pb_learn,
pb_payroll_ai_insights, the three P1 and eleven P2a manifest modules (only `learn_manifest.py` differs from live), plus
manifest-less JS copies of pb_hub, pb_import_kit, pb_payai_actions for the node suites; first in a private addons path. Own ports
8461–8464. Base and branch on the same clone, `-u pb_learn,pb_payroll_ai_insights` each time. No release ran during the work
(last deploy-notes line DONE 2026-12-05 06:38 UTC).

| Chunk | Base `ceae2804d` | Branch |
|---|---|---|
| pb_learn part 1 (20 classes) | 294 · 1 failed · 1 error | 294 · 1 · 1 (first branch run 2 · 1: `test_08` wanted `pw-paydata` un-reserved — fixed, re-run) |
| pb_learn part 2 (incl. TestPlainwordsP2b) | 145 · 4 · 0 | **149** · 4 · 0 |
| /pb_payroll_ai_insights | 139 · 1 · 2 | **143** · 1 · 2 |

**0 new failures, 0 fixed.** The 8 new tests (TestPlainwordsP2b ×4 incl. the node suite on node 18, TestPlainAnswerStyle ×4) all
pass. Shared failures, none in code this phase touched: `TestAnchorRegistry.test_05` (anchors drift; output identical base vs
branch), `TestComposer.test_03b`, `TestGuideTruth.test_02` / `test_02b` and `TestLearnrevP4.test_c1` (truth gate: **identical
error list base vs branch**, the base count of 12), `TestPayaiCalmP2.test_09` (stale pin, P1 open item 6),
`TestEgressSeams.test_04e`, `TestOneChatConversation.test_1_17`, `TestOneSession.test_01` ("Cursor already closed").
NOT RUN: the product modules' own suites (/pb_payruns etc.) — not upgraded on the clone, and this phase changed none of their files.

### 3c. Browser walk (clone, 127.0.0.1:8463 via ssh tunnel, 1440 × 900 unless stated)

Two throwaway logins made on the clone only: one with the QA user's groups (PayAI on), one without the PayAI group (implication
removed on the clone, C18). Logged in through `/web/session/authenticate` (C20).

| # | Result | Evidence |
|---|---|---|
| W1 L2 in the drawer | **pass** — Screen guide › Start the lesson; all 10 steps: an Example box on every one, order Look at › It means › It affects › Example › Press; the spotlight ring on the step's control (This month box etc.); step 6 hands over to the practice copy (Example there too) and back; quiz reads well, the right answer explains with the screen's words; Lesson done | lines read by script; screenshots in the session |
| W1 note | step 7 (Reject, anchor `pk-rejected`) says "That control is not on this screen right now" — the clone has 0 rejected pay runs, so the folded list is not drawn (unchanged behaviour) | |
| W2 L2 on the Learn page | **pass** — Help › Lessons › Runs › Full lesson: 10 / 10 steps draw the Example on the practice copy | |
| W3 field step | **pass** — L2 step 2 (`payruns.stage`) shows the field's plain first paragraph ("A pay run is the job of paying one group of staff…") and its example | |
| W4 "Who approves this pay run?" with PayAI | **pass** — answer in the PayAI chat stream (`payai-embed`): tone-B paragraph, the Example box, steps with Show me, Grounded in, Open the lesson | |
| W5 "Why is my run stuck waiting?" with PayAI | **pass** — same; after submitting one draft on the clone, its card reads "Sign-off 1 of 3 · Payroll check" / "in progress" / "With Demo User" — the wording the new text quotes | |
| W6 both questions without PayAI | **pass** — the drawer's own stream ("Ask about this screen…"), the same Example box and Show me buttons | |
| W7 Show me | **pass with a pre-existing fault** — Show me finds the waiting card and flashes it, but the board lands 5,477 px past it: the drawer closes after the scroll and the board re-flows from one column to three. Same code path before this phase (open item 5) | positions read by script |
| W8 390 px | **pass** — the Example box 338 px wide inside the drawer, page scroll width 390 | |
| W9 console | **pass** — no errors or warnings on the final loads (only "connection lost" while switching login on a live page) | |
| W10 walk fix | the Example box had a 16 px gap under its text (browser paragraph margin; the field card resets its own `p`). Fixed in guide.scss, pushed to the walk server, assets cleared, re-checked (margin 0) | |

White-label: no "Odoo" in any Example or rewritten line (tests T3b / T5; the language gate bans it).

Clean-up (checked after): clone database dropped (0 `pwtext%` databases), its file folder gone, `/tmp/pwt` (conf, stages,
logs, login file) removed, 0 `pwt-*` units, ports 8461–8466 closed, the only odoo-bin left are the live service and the sibling
agent's own clone run, local tunnel stopped (8463 free), browser page closed, local copy of the logins deleted. The walk logins
lived only in the dropped clone. Nothing live was touched (two read-only queries: module states and the Guide switch on the
served databases).

## 4. Rewritten (ids)

- Lessons: **L2** (10 steps + quiz), **L1** (10 steps + quiz).
- Answers (24): needreview, approve (all four role variants), reject, checkfinal, affectrun, bhxh (+ simpler), bhyt, netpay, retroq,
  whichconfig, whichlane, howmanyslips (+ simpler), variance, rejectright, payrollready, monthloop, getpaid, whoapproves,
  stuckwaiting, sentbackvsturneddown, thisrunonly, notaddup, changeroute, currency. `showMe`, `watch`, `try`, `src` meaning, match
  phrases unchanged; whoapproves / stuckwaiting from `answers.*.B`.

## 5. Old text found wrong about the screen (checked against the code; fixed where it is in my scope)

| Where | What it said | What is true | Fixed here? |
|---|---|---|---|
| L1 step 5, answer `thisrunonly`, answer `affectrun` warn | "What should these values do?" with Update Payobook / This run only | On all 5 databases `pb_payroll_templates` replaces it with "Compute now. Choose what to keep afterwards." (file used once), then **Review input changes** → "This payroll only" / "Keep selected for future payrolls" (may need approval); anchor `pw-paymode` is gone | yes |
| **P1 manifest field `runpayroll.pay_data_mode`** (card + Fields row) | the same choice, as if on screen | same as above: no database shows it | **no** (manifests out of scope) — open item 1 |
| **P1 manifest field `runpayroll.coverage`** | compares the PEOPLE in the run with the names in the file ("45 of 48", "a button to add them") | Coverage counts the scheme's spreadsheet COMPONENTS the file feeds ("9 of 12 spreadsheet components are fed by this file"); missing ones use their fallback value. People missing from Payobook appear later, under Need review, with Add these people | **no** — open item 2 |
| PayAI onboarding prompt, HOW TO RUN PAYROLL step 2 and step 5 | the Update / This run only choice; "Home › Approvals (My turn)" | see above; Home's tab is **Inbox** and its tab is **My approvals** | **no** (S5 is style only) — open item 3 |
| answers `approve` (any / manager / no_access) | "Home › Inbox, My turn" | the tab is "My approvals" | yes |
| L1 step 3 | "A computed run keeps its dates" | ← Back edits them; a draft run's dates stay editable | yes |
| L1 step 4 | "shows Add pay data instead of Compute" | buttons are "Review pay data" / "Compute payslips" | yes |
| L2 step 9 | "After Done, a correction is a retro line" | a Done run that nobody has been paid from can be **Set back to draft** (must be approved again) | yes ("once anyone has been paid") |
| L2 steps 1, 3, 4; whoapproves / stuckwaiting samples | "1 waiting for approval", "HR lead review · With …", "marked Sent back" | "1 is waiting for a sign-off"; "Sign-off 2 of 3 · HR lead review" + "With …" on a second line; a "Sent back by …" line (no badge) | yes |
| whoapproves step 3 | the run's page "says the whole route" | the visible page says "It is with X now, for "step""; the whole-route sentence is only in the classic layout | yes |
| retroq | "its drawer names the month being made good" | could not establish — removed | yes |
| Product, not text: wizard message | "a draft can be deleted" on the Runs board | the board has no delete control (`pb_payrun_wizard.py:187-189`) | no — open item 4 |
| Product, not text: board footnote | total "adds up <company currency> only" | the month total shows "—" when currencies differ | no — open item 4 |
| Product, not text | "Open the approval" | opens the general Approvals page, not that request | no (text does not promise it) |

Could not establish (kept the old wording or left it out): whether "Only when… an amount" is a step type or a condition in the
route builder (kept as it was); the exact punctuation of the This month sentence and the result line's money format (examples
say "about 1.24 billion đồng"); the practice company's July / June figures in `variance` (kept as before).

## 6. Left for the writers

50 lessons / 353 steps and 71 answers (89 counting role variants) in data.js today. Done: 2 lessons / 20 steps, 24 answers.
**Left: 48 lessons / 333 steps, 47 answers** (7 of them `screens: "*"`: whatpage, whatnext, fixerror, practice, compliance, howrun,
firstday). Per station (lessons / steps / answers whose first screen is that station):

| Station | L / steps / A | Station | L / steps / A | Station | L / steps / A |
|---|---|---|---|---|---|
| access | 1 / 6 / 1 | formula | 1 / 9 / 3 | paybands | 1 / 6 / 1 |
| adjust | 1 / 7 / 0 | fullfinal | 1 / 6 / 0 | payreview | 1 / 9 / 1 |
| afterrun | 1 / 8 / 0 | govreports | 1 / 6 / 2 | payslips | 1 / 7 / 2 |
| approvals | 1 / 10 / 0 | growth | 1 / 5 / 0 | peoplemore | 1 / 5 / 0 |
| blueprint | 1 / 9 / 1 | hiring | 1 / 9 / 2 | probation | 1 / 5 / 1 |
| compliancemore | 1 / 5 / 0 | hiringnumbers | 0 / 0 / 1 | proration | 0 / 0 / 1 |
| contractdocs | 1 / 6 / 0 | hiringrole | 1 / 10 / 3 | records | 1 / 7 / 1 |
| contractends | 1 / 5 / 0 | hiringsetup | 1 / 8 / 1 | reportbuilder | 1 / 6 / 0 |
| contracts | 0 / 0 / 1 | import | 1 / 8 / 1 | reportpdf | 1 / 7 / 0 |
| dashboard | 1 / 9 / 1 | insights | 1 / 6 / 1 | reports | 1 / 6 / 0 |
| decisionroom | 1 / 6 / 1 | integrations | 1 / 6 / 1 | schemes | 1 / 7 / 0 |
| docstudio | 1 / 8 / 0 | joiners | 1 / 6 / 1 | statutory | 1 / 8 / 4 |
| employees | 1 / 9 / 3 | mapping | 1 / 10 / 1 | structures | 1 / 5 / 0 |
| excellayout | 1 / 7 / 0 | matrix | 1 / 8 / 0 | treatment | 1 / 7 / 0 |
| exits | 1 / 6 / 1 | offerletters | 1 / 6 / 0 | wfclose | 1 / 6 / 1 |
| explorer | 1 / 6 / 0 | orgchart | 1 / 10 / 1 | wftime | 1 / 7 / 0 |
| formbuilder | 1 / 5 / 0 | | | wftoday | 1 / 5 / 1 |
| | | | | workforcean | 1 / 5 / 0 |

Field steps in those lessons already read the field's plain paragraph and example (S2), so their "It means" needs no writer.

How the rewrite was done (for the next writers): `p2b_text.py`-style spec (new English per key / block, an Example per step or
block) applied in place by a small script that finds each `B()` call by its current English inside the lesson / answer and swaps
only the English, keeping the old Vietnamese; Examples inserted as `eg: B("…")` / `{ k: "eg", v: B("…") }`. Kept in the scratchpad,
not committed; the method is two dozen lines on top of `apply_translation.b_calls`.

## 7. to_translate.json — 702 rows

`python3 docs/handovers/plainwords/tools/export_for_translation.py` (base `origin/19.1`):

| Source | no_vi | en_changed | new | total |
|---|---|---|---|---|
| data.js (lessons L1, L2, the 24 answers, field-step Examples carried by data) | 40 (the new Examples) | 208 | 31 (rewritten blocks that also moved down when an Example was inserted) | **279** |
| learn_manifest.py | 0 | 26 | 383 | 409 |
| chrome (I18N) | 0 | 0 | 14 | 14 |

The 409 manifest and 14 chrome rows are P1 / P2a text that is not on `origin/19.1` yet; **it already has fresh Vietnamese** written
with it. For Codex's handover, `--scope data` gives the 279 rows this phase created; after the PLAINWORDS merge to 19.1 the full
export drops to the same. Ids: `data:lessons.L2.steps[3].means`, `data:qa[whoapproves].blocks[1].v`,
`manifest:pb_payruns:payruns.fields[net].plain`, `chrome:<key>` (chrome is applied by hand). `apply_translation.py rows.json`
takes `{id, vi}` (with `en`, or the `en` of the same id in to_translate.json) and refuses stale English, unknown ids, empty
Vietnamese, ambiguous duplicates and chrome.

## 8. Changed modules and release tier

| Module | What changed |
|---|---|
| pb_learn | engine/runtime.js (`egHTML`), coach/lesson_panel.js (eg in stepView / linesHTML), coach/coach.js (`eg` block, not spoken), coach/guide.scss (two spacing rules), static/content/learn_content.json (regenerated), tests (guide_truth.py `NOT_RETIRED`, test_plainwords_p2b.py, js/plainwords_p2b.test.mjs, `__init__`) |
| pb_payroll_ai_insights | models/payroll_ai_engine.py (`PLAIN_ANSWER_RULES` in both answer prompts, one wording change), tests/test_plainwords_prompt.py, `__init__` |
| docs | data.js (L1, L2, 24 answers), gen_learn_data.py / jargon.py / export_manifests.py / test_step_shape.py / test_plainwords_p2b.py, plainwords tools (export, apply, test), to_translate.json, ledger, this report |

`pb_learn/i18n/vi_VN.po` unchanged (C6). No manifest file changed. Suggested tier: **normal** — JS / SCSS / static
content plus one Python constant; `-u pb_learn,pb_payroll_ai_insights`, asset refresh. Rebase onto `origin/19.1` first; the
sibling P1b branch also regenerates `learn_content.json` (regenerate after merging).

## 9. New ledger rows

W30–W36 (added to PLAINWORDS_LEDGER.md): English-only only for an Example; field-step text now meets the lesson gates; the
removed pay-data choice; no new non-Example lines in an English phase; the inbox and card words; export ids; zsh word splitting.

## 10. Commits (no push)

| Commit | What |
|---|---|
| `82fc30ea4` | an Example (eg) on lesson steps and answers; field steps speak the field's plain words |
| `06dd25cd3` | draw the Example as the field card's amber box on every step and answer surface |
| `057993128` | PayAI writes typed-question answers in the plain style |
| `055e51295` | lessons L1, L2 and the 24 pay-run answers in plain words, with examples |
| `6be03732c` | translation export and apply tools for the Vietnamese pass |
| `fc07ea8bd` | tests for the Example, field steps and the rewritten text |
| `e2e80b349` | keep the truth gate at its base count |
| `f8f67e8dd` | pw-paydata is now taught (L1 step 5), so it is no longer reserved |
| `b5570771b` | no stray paragraph gap inside the Example box in lessons and answers (walk) |
| (this report) | P2b report + ledger W30–W36 |

Trailer `Co-Authored-By: Claude Opus 5.5` (§2 item 13).

## 12. Design bar (1–5)

Hero moment **4** — a novice reading "Who approves this pay run?" now gets everyday words, then a worked case in the same amber
box the field cards use, then the steps. Zero dead ends **4** — no Example ⇒ no box; the one dead end seen (Show me landing past
the card) is pre-existing (open item 5). Plain language **4** — tone B, every payroll word explained on first use in the rewritten
text; the field steps' "It affects" lines still come from older manifest text (`if_changed`), which is terser. Motion **n/a**.
Concision of the chrome **5** — no new buttons or labels.
**Weakest point:** the rewritten lines carry their OLD Vietnamese until the translation pass, so a Vietnamese reader sees the
old, terser text (and English Examples) meanwhile — by the owner's choice.

## 11. Open items (for Fable)

1. **`runpayroll.pay_data_mode` field help** (P1 manifest) describes Update Payobook / This run only, which no database shows
   (`pb_payroll_templates` replaces it; `pw-paymode` is gone). Its card is unreachable on the screen today; the PayAI Fields
   card still lists it. Rewrite it for "Compute now. Choose what to keep afterwards." or drop it.
2. **`runpayroll.coverage` field help** (P1 manifest, EN + VI) is wrong: Coverage counts spreadsheet components fed by the file,
   not people ("45 of 48"). Needs a rewrite (+ Vietnamese).
3. **PayAI onboarding prompt facts**: HOW TO RUN PAYROLL still teaches the old pay-data choice, and says "Home › Approvals
   (My turn)" (the screen says Home › Inbox, My approvals). S5 was style only, so left; a one-paragraph fix.
4. Product, not text: the wizard tells people a draft "can be deleted" on the Runs board, which has no delete control; the
   board's currency footnote says the total "adds up <company currency> only" while it shows "—" for mixed currencies.
5. **Show me on the Runs board** lands past a waiting card (W7): `flashRing` scrolls while the drawer is docked (board in one
   column), then `showMe` closes the drawer and the board re-flows to three columns. Pre-existing; fix by closing first, then
   flashing on the next frame.
6. `to_translate.json` carries 409 manifest + 14 chrome rows that already have new Vietnamese (P1 / P2a, not yet on 19.1):
   give Codex `--scope data` (279 rows) or re-export after the merge.
7. The 7 `screens: "*"` answers were not rewritten (they belong to every station).
8. Three manifest sentences over 28 words now show in lessons (§2 item 5) — fine by D3, flagged for the field-text writers.
9. L2 step 7 points at the folded Rejected list, which is not drawn while there are no rejected runs (W1 note) — consider
   anchoring it on the card's Reject button instead.
