# PAYAI CALM — P2 report (calm details and close-out)

Branch `payai-calm`, worktree `gitlocal-worktrees/payaicalm`, base `e26d4968c` (the P2 handover commit on
the rebased branch). Built, tested and walked by Opus 2026-12-05. Not pushed, not deployed, no manifest
versions bumped, no rebase.

## 1. Scope

| Item | Result | Notes |
|---|---|---|
| S1 Earlier fold | done, 1 deviation | Two or more history rows at the TOP of the stream fold under one centred quiet pill "Earlier · N answers" (clock-rewind icon, `c-earlier`, `aria-expanded`). Open: one row per answer, its time on the right (today HH:MM, else the day), pressing a row = today's Show again, the answer drawn in place. N = 1: today's row. Pure `earlierGroups` / `earlierHTML` in guide_panel.js, used by both streams; fold state in the drawer (`earlierOpen`, folded again on close) and folded into `chatPlace` (C9). An open answer keeps the group open; pressing the pill to fold also puts the open answer away (otherwise the pill could not fold). **Deviation:** the pill is drawn BEFORE the message loop (the fold is always the first rows), not inside it — a pin (`test_onechat_ui.test_02f`) and cards.xml's xpath need the loop's first child to be the message div (ledger C17). |
| S2 Suggestion row | done, 3 decisions | One sideways-scrolling line of quiet chips directly above the typing box, both streams, tab order stream → row → box. Shown only after a message from the person on this screen; ≤ 4; never the last question; never Screen guide / Explain (D3 — tested on every real screen, EN + VI, Guide on + off, PayAI or not); hidden in lesson mode, while recording, with nothing to offer, and when it would leave the stream under 320 px (measured: ResizeObserver on the chat's stream; `visualViewport` resize in the guide-only stream; `rowFits` gives the same answer with or without the row, so it never flickers). Right-edge fade = CSS mask + an end spacer (no JS). **Decisions:** (a) the screen question `whatpage` ("What is this screen for?") is never offered in the row or the moved block — it is "Explain this screen" in other words (D3 spirit); (b) where PayAI may act, one of the four slots is kept for "What can you do?" (spec order: questions, then it); (c) **walk finding:** the row waits while a "You moved to …" or opening block is live — back on a screen where the person had asked before, both offered the same questions. |
| S3 Moved-screen choices | done, 2 additions | Divider "You moved to {screen}" + compact block: amber strip only when something needs you, ≤ 3 one-line chips (Screen guide · Fields (n) when n > 0 · the screen's first own question). No greeting / tiles / Or ask / promise. Guide off: divider + first two questions. Pure `movedCardHTML` (Access filtered, C8). Two moves without a message → one block (chat already updated in place; now also tested). **Additions:** (a) an older live block (a card came after it) becomes its "On: …" divider — before, two live blocks both drew the CURRENT screen; (b) a stream holding only earlier conversations (a fresh page load) opens on the full opening card with the greeting (mock-up `helloHTML`: Earlier pill + hello) instead of "You moved to …" (`fromHistory` flag on loaded rows, `opening` on the context turn). (c) The guide-only stream did not mark screen moves at all; it now does, exactly like the chat (`_noteScreenLocal`, collapsed on send). **Walk fix:** the block stays in view when it moves screens or grows as the Guide arrives. |
| S4 Plan / receipt / blocked / cancelled cards | done (looks only) | cards.scss only: white, 1 px #E4E1F2, radius 16, padding 14; the tier colour moved from a coloured head band to a soft tint behind the badge; one solid #5A4BB0 button per card (a second primary is drawn quiet), outline/ghost buttons quiet; Undo = one thin quiet line with a quiet button; "Cancelled · Nothing was done." is a quiet line, not a box. No text / logic / template change; all PayAI node suites untouched and green (client_fix's 1 known failure). |
| S5 Greeting name | done | `givenName(name, lang)`: last word when the helper speaks Vietnamese or the name has ă â đ ê ô ơ ư or a tone-marked vowel; else first word. No name → "Hi. You are on Runs." / "Xin chào. …" (new key `hiNoName`). Walk: "Chào An." for Nguyễn Văn An. |
| S6 Words | done | EN + VI in data.js, regenerated (`--check` clean, `vi_VN.po` byte-identical): `gOpenInGuide` "See all fields in PayAI", `swGuideTitle` "Screen guide and field cards", `swGuideBody` (two sentences: the Screen guide button, the (i)), `capExplain` "Screen guide: what this screen is for and what its numbers mean." `libGuide` unchanged. New: `earlierN`, `suggestedQs`, `movedTo`, `hiNoName`. One sentence added to the dashboard lesson step "PayAI is on every screen" and to tour `sc_welcome` › `copilot`: "The Screen guide button at the top of PayAI says what the screen is for." (VI equally). No anchor or "look" target changed. |
| S7 Left over | done, 1 NOT RUN | Read answers aloud toggled off → on → off (menu `aria-checked` false/true/false, no console error, no consent card). **Use my voice: NOT RUN** — no user can be offered it on a clone: it needs the voice switch on (it is), a speech provider ready (false: the AI connection is off on every clone by rule C5/LR17) and the person's voice consent "declined" (all "unset"). B1–B15 regression: see §4. |

Commits: S1, S2, S3 and S5's code share one commit (their hunks interleave in coach.js / guide_panel.js /
the chat; interactive staging is not available) — same deviation as P1.

## 2. Tests

Node (local, node 24; the same files run on the server through the Python wrappers):

| Suite | Before (base) | After |
|---|---|---|
| `calm2.test.mjs` (new, T1–T7) | — (crashes on base: `earlierGroups is not a function`) | **103 passed, 0 failed** |
| `calm.test.mjs` | 95 / 0 | 95 / 0 |
| `guide_panel.test.mjs` | 127 / 0 | 127 / 0 |
| `lesson_panel.test.mjs` | 118 / 0 | 118 / 0 |
| `library.test.mjs` | 107 / 0 | 107 / 0 (1 assertion changed, §3) |
| PayAI `client_fix` | 67 / 1 failed | 67 / 1 failed — the same pre-existing `arrivalSuite crashed` (output identical apart from temp paths) |
| PayAI `gaps_doors` / `onechat_oc2` / `onechat_oc3` / `onechat_rich` | 10 / 167 / 266 / 90 | 10 / 167 / 266 / 90, 0 failed |

Every new test fails on the pre-P2 code: calm2 crashes on base; with the new pb_learn but the OLD chat
module, its two chat checks fail (older live block not demoted, no opening card after a reload);
`test_payaicalm_p2.py` on base: 2 fail + 3 errors (all five tests).

Python `pb_learn/tests/test_payaicalm_p2.py` (new; T8 + rails): offline stub run **5 passed** (test_00 runs
calm2 in node). Offline stub run of every test file in the three modules (C11): base 212 pass / 39 fail /
48 error / 314 skip, after 217 / 39 / 48 / 314 (the 5 extra passes are `test_payaicalm_p2`; the
fails/errors are stub artefacts and exactly the same set — diffed).

Learn content: `gen_learn_data.py --check` clean; `pb_learn/i18n/vi_VN.po` unchanged (C6; the vi guard
tool is a deploy-time database snapshot, nothing to compare here). Offline truth gate
(`docs/handovers/learnrev/tools/truth_offline.py`): **13 errors base, 13 after** (identical list).

### 2b. T10 on a throwaway clone (server `Payobook19v2`)

Clone `pcalm_p2`: `pg_dump payobook --exclude-table-data=hr_payslip_line` into a TEMPLATE database (hidden
from the live job runner and web); jobs / mail / AI connection off and every `*api_key*` blank before
odoo-bin ran (checked 0 / 0 / 0 / 0, employees 4,585 = live); staged from `git archive` (the three modules
first in a private addons path + JS-only manifest-less neighbours, C12); upgrade exit 0, 0 errors. Own
ports 8421–8426. The same four chunks then ran on the BASE code (`e26d4968c`) on the same clone.

| Chunk | Branch (HEAD) | Base (`e26d4968c`) |
|---|---|---|
| pb_learn part 1 (20 classes) | 294 tests · 1 failed · 1 error | 294 · 1 · 1 |
| pb_learn part 2 (18 classes incl. TestPayaiCalmP1 / P2) | 139 · 3 · 2 | 134 · 3 · 2 |
| /pb_payroll_ai_insights | 135 · 1 · 1 | 135 · 1 · 1 |
| /pb_payai_actions | 281 · 1 · 47 | 281 · 1 · 47 |
| **Total** | **849 · 6 · 51** | **844 · 6 · 51** |

**The 57 failing tests are exactly the same set on base and branch (diffed): 0 new, 0 fixed.** The 5
extra tests are `TestPayaiCalmP2` (all passed, its node run included — calm2 also run by hand on the server's
node 18: 103 passed). The failures are the ones P1 listed (truth gate / practice copies / anchors drift vs
newer live neighbours, `TestComposer.test_03b`, the two Right-now pins that need modules absent from a
partial stage, `test_egress::test_04e`, 47 pb_payai_actions errors from the AI connection being off — 39
"PayAI is not configured" — and stubs vs newer neighbours) plus one that is new since P1 on BOTH codes:
`TestOneChatConversation.test_1_14c_refusals_write_nothing` (error on base too — live neighbours moved;
another session released pb_learn / pb_payroll_ai_insights / pb_payai_actions at 03:20–03:28 UTC, commit
`49fbb1a1`, during this run; my runs waited for its DONE line, nothing of mine was killed).

## 3. Old assertions changed (with reason)

- `library.test.mjs` "… and is applied once the screen is grounded": a Guide opened (Library / ⌘K) for a
  screen not grounded yet used to add exactly ONE turn when the screen arrived; it now adds two — the
  "You moved to …" block (the guide-only stream now marks moves, as the PayAI chat always did) and then
  the card. The assertion checks both.
- Nothing else changed. (A first draft moved the marker's line into guide_panel.js; `onechat_oc2` loads
  coach.js with guide_panel stubbed and failed, so the line stayed in coach.js — ledger C16.)

## 4. Browser walk (clone `pcalm_p2` of payobook on 127.0.0.1:8423 via ssh tunnel)

Logins: three throwaway users made on the clone with the QA user's groups (Ash Mehta; Nguyễn Văn An,
Vietnamese; Mai Guide, no PayAI group) plus the clone's Demo User (password set on the clone only) for the
decide card. Login through `/web/session/authenticate` (the login page has reCAPTCHA). Guide ON unless
stated. Screenshots in
`/private/tmp/claude-502/-Users-adity-Documents-GitHub-gitlocal/d53aec4a-cf8e-47c4-9d80-f526912cb449/scratchpad/walk/p2_*.png`.

| # | Result | Evidence |
|---|---|---|
| W1 Earlier fold | **pass** — after 3 answers + reload: one pill "Earlier · 3 answers", folded; open → 3 rows with times (13:52, 13:54, 13:57); pressing a row drew its answer in place (`aria-expanded` true); pill again folded it; one scroll; then the full opening card with greeting below the pill (as the mock-up) | p2_w1_earlier_folded.png, p2_w1_earlier_open_row.png |
| W2 Suggestion row | **pass** — none before the first message; after it one line of 4 chips (3 questions + What can you do?), no Screen guide, fades right, scrolls; pressing "Who approves this pay run?" asked it (in the transcript) and the row then left it out | p2_w2_opening.png, p2_w2_row_first.png, p2_w2_chip_asked.png |
| W3 Screen change | **pass after fix** — "You moved to Connections" + 3 chips, no greeting / tiles; moved again (Transformations tab, then Pulse) → still one block; after a Screen guide card, moving on demoted the older block to "On: Pulse" and the new one shows the amber strip on Runs. **Finding fixed:** back on Runs the row ALSO showed under the block (same questions twice) and the block sat half below the fold | p2_w3_moved1.png, p2_w3_moved2_one_block.png, p2_w3_back_runs_before_fix.png, p2_w3_back_runs_after_fix.png |
| W4 Command cards | **pass (1 part not walkable)** — prepare: plan card (one solid "Do it"), Do it → receipt with the Undo line "9:52 left" + Withdraw → "Withdrawn"; Cancel → quiet "Cancelled · Nothing was done."; decide (Demo User): plan with the typed word, button lights on APPROVE, approved → receipt; blocked card ("I could not find that") as Ash. "Can you pay everyone now?" goes to the AI model, which is off on the clone ("That did not work …"), so the never-tier card was not drawn | p2_w4_plan.png, p2_w4_receipt_undo.png, p2_w4_cancelled.png, p2_w4_decide_typed.png, p2_w4_decide_done.png, p2_w4_blocked_jump.png |
| W5 Vietnamese | **pass** — "Chào An. Bạn đang ở Các đợt lương."; row aria-label "Câu hỏi gợi ý", 4 VI chips; "Bạn đã chuyển sang Liên kết" + Hướng dẫn · Các trường (6) · question; "Trước đó · 3 câu trả lời" with rows | p2_w5_vi_moved.png, p2_w5_vi_earlier_open.png |
| W6 Guide off | **pass** — old Guide-off opening card; row after a question (no Explain); "You moved to Connections" + the screen's first two questions only | p2_w6_guide_off_moved.png |
| W7 No PayAI group | **pass** — guide-only stream (no chat): opening card "Hi Mai."; row after a question (no What can you do?); two moves → one block; a question collapses it to "On: Mapping › Connections" and the row returns. W1 here: no history exists for this stream → no pill (empty state: nothing drawn) | p2_w7_guide_only_moved.png |
| W8 390 px / 1280 docked | **pass** — 390×844: drawer 0–390, page scrollWidth 390, nothing wider than the drawer, row 388 px wide scrolling to 876 px, box under it; 390×520 (keyboard-sized): stream 304 px → row hidden, box visible; back to 844 → row back. 1280×800 docked 420 px, nothing overflows, "Jump to latest" sits above the row | p2_w8_390_opening_after_reload.png, p2_w8_390_row.png, p2_w8_1280_docked.png |
| W9 S7 + B1–B15 + console | **pass (1 NOT RUN)** — Read aloud toggled; Use my voice NOT RUN (above). B1 header, B2 opening card, B3 pill twice → 1 card, B4 Fields find box keeps focus (2 rows hidden for "pay"), B6 typed question, B7 screen change, B8 lesson → Ask a question → "Lesson paused · Step 1 of 10" → Continue → Leave, B9 "Playing · step 1 of 8" → Stop, B10 language flip (pill, Earlier pill), Dock ↔ Float, Clear conversation (empty stream → opening card, no pill), B11–B15 as W2–W8. B5 (Right now Show / Fix) not re-run: its renderer is unchanged. Console: no errors from this work; white-label scan of the drawer (text, titles, labels, placeholders): no "Odoo" | above |

Clean-up (checked after): clone database dropped (0 `pcalm%` databases), file folder gone, `/tmp/pcalm2`
(confs, stage, logs, login file) removed, units 0, ports 8421–8426 closed, no `odoo-bin` of mine, local
tunnel closed, local copy of the logins deleted. The walk logins and the Demo User password change lived
only in the dropped clone. Nothing live was touched.

Walk incidents (not code): the local ssh tunnel dropped once (the first question failed "That did not go
through"; tunnel restarted with keep-alive). **Pre-existing bug seen twice:** a brand-new user's first
drawer open creates TWO PayAI conversations in the same 25 ms (status and history calls both create
one); the markers go to one and a reload picks the other, empty one — the earlier answers vanish. Not P2
code (Python, `get_or_create_session`); I deleted the empty duplicate on the clone to finish W1/W5.

## 5. Truth gate and anchors (clone, base vs branch)

| Check | Base (`e26d4968c`) | Branch |
|---|---|---|
| Truth gate `TestGuideTruth.test_02` (files say what the code says) | 12 errors | 12 errors (same list) |
| Truth gate `test_02b` / `TestLearnrevP4.test_c1` (practice copies) | fail, 3 lines | fail, 3 lines (same) |
| Anchors registry `test_05_no_stray_anchors` | 10 stray anchors | 10 (same) |
| Offline truth gate (`truth_offline.py`, this checkout) | 13 errors | 13 errors (same) |

So both are at their base: this phase adds no truth-gate error and no anchor. They are NOT at 0: the
branch's Learn manifests trail newer neighbour modules on the server (pb_contracts, pb_govt_reports
"Tax returns" / `gr-forms`, pb_payruns, pb_hr_payroll_vietnam, pb_payrun_wizard, pb_payslip_review,
pb_pay_delivery, pb_approval_config) — the drift P1 reported. Re-check after the rebase on the real deploy.

## 6. Changed modules and release tier

| Module | What changed |
|---|---|
| pb_learn | coach.js, coach.xml, guide_panel.js, guide.scss, static content (learn_content.json), tests (calm2, test_payaicalm_p2, library) |
| pb_payroll_ai_insights | ai_insight_chat.js / .xml (fold before the loop, suggestion row, `fromHistory`, moved-block rules, keep-in-view) |
| pb_payai_actions | static/src/scss/cards.scss only |

No Python model, route or data change. Suggested tier: **normal** (JS / XML / SCSS / static content). After
the rebase onto `origin/19.1`, which has moved 4 commits since this branch's base (two touch
ai_insight_chat.js/xml and coach.js; `git merge-tree` shows a clean merge — ledger C19).

Lessons / tours changed: dashboard station lesson step "PayAI is on every screen" (`means`, one sentence),
scenario `sc_welcome` step `copilot` (`means`, one sentence). Anchors unchanged.

## 7. Design bar (1–5)

Hero moment **4** — the reload now opens like the mock-up (Earlier pill, greeting, strip, three choices).
Zero dead ends **4** — no empty pill, no empty row, the row stands aside for the keyboard, a lesson,
recording and a live block of choices. Plain words **4**. Motion **4** — same 160 ms fade-up, nothing under
Reduce motion. Concision **5** — a screen change is one line and three chips instead of the whole card; one
set of choices at a time. **Weakest point:** the moved block can offer the question the person just asked
on that screen (it does not know the last question; the row does).

## 8. New ledger rows

C16 (PayAI node suites stub guide_panel), C17 (the loop's first child must stay the message div), C18 (every
internal user has PayAI — removing it on a clone), C19 (origin/19.1 moved after the rebase), C20 (clone
test logs are the `.out` files; log in through `/web/session/authenticate`), C21 (pre-existing double
conversation for a brand-new user).

## 9. Commits (no push)

| Commit | What |
|---|---|
| `b31bc478f` | Calm the helper's stream: Earlier fold, suggestion row, moved-screen block, given name (S1, S2, S3, S5 code; both streams) |
| `3a1783503` | PayAI's plan / receipt / blocked / cancelled cards in the helper's card family (S4, cards.scss only) |
| `211655a15` | Words: "Screen guide" where they named the old panel; new keys; the lesson and tour sentence (S5 + S6) |
| `e36a1528c` | Tests: calm2.test.mjs, test_payaicalm_p2.py, the one library assertion |
| `51e49f2e3` | Walk fixes: one set of choices at a time; keep the moved block in view |
| (this report) | P2 report + ledger C16–C21 |

## 10. Open items / for Fable

1. Pre-existing: two PayAI conversations on a new user's first open (§4) — a server-side fix (one session
   per user, created once) belongs to a separate small task.
2. The moved block may repeat the question just asked on that screen (minor; passing the last question into
   `movedCardHTML` would fix it).
3. Returning to the screen of the last message without asking shows "You moved to <that screen>" (spec
   rule: one block, updated). Dropping the block in that case is an option.
4. Only history MARKERS fold; PayAI's own past commands after a reload are drawn in full (spec scope).
5. Use my voice and the never-tier card cannot be walked on a clone (AI connection off by rule).
6. Rebase onto `origin/19.1` before release (clean merge preview).
