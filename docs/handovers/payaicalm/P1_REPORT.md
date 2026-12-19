# PAYAI CALM — P1 report (one scroll, one chat)

Branch `payai-calm`, worktree `gitlocal-worktrees/payaicalm`, base `3bcebfacc` + handover `9a6d6789e`.
Built and tested by Opus 2026-12-05. Not pushed, not deployed, no manifest versions bumped.

## 1. Scope

| Item | Result | Notes |
|---|---|---|
| S1 Header | done, 1 deviation | mark · PayAI · place chip · Screen guide pill · … · close. Explain, dock and language buttons gone from the header; More starts with an English / Tiếng Việt row (current marked, `menuitemradio`) and Dock / Float (Guide on and ≥ 1280 px, decided in JS so the arrow keys never land on a hidden item). Arrow / Home / End walk every item (walked). **Deviation (walk finding):** the chip draws the pin + the short place ("Runs"); the word "On:" is kept for screen readers only — at 420 px beside the worded pill "On: Runs" collapsed to "On: R…", and in Vietnamese "Đang ở: …" to "Đ…". Full place stays the tooltip. |
| S2 Remove the split | done | No `.lrn-gask`, no Guide panel, no fold: `gFolded`, `c-gshow`, `c-gsec`, `_chatSent`, `convo`, the per-screen keep-open and section memory (`pbLearnGuideShow` / `pbLearnGuideSec`), `--lrn-guide-max` all removed. `guideArgs` still returns the Guide's arguments (no side effect). `.lrn-guide` survives only as the lesson pane. |
| S3 Guide cards | done, 2 additions | `gcard` / `gfields` / `gnow` turn kinds rendered by `_turnHTML` for both streams; pure renderers `guideCardHTML`, `fieldsCardHTML`, `nowCardHTML`, `quietLineHTML`, `isLiveGuideTurn` in guide_panel.js built from the old section bodies. Live = newest of its kind on the screen on show (`_gLive`), else one quiet line. Pressing again when the live card is last: scroll + one glow. Not stored on the server. Find box delegated from the root; stable Markup per turn in the guide-only stream (C1). **Additions:** (a) `dropAccess` now also drops before / next chips to the Access screen, and the Screen guide card filters itself (C8 — the old client filter only covered the path and Right now); (b) the first card in an empty stream leaves the one-line "On: Payroll › Runs" divider, exactly as a first message does (walk: without it the opening card vanished without a trace). |
| S4 Opening card | done | Greeting ("Hi {first word}. You are on {screen}." / "How can I help?"), amber strip only when `actionable > 0` (1 row with a button → that row's own action; otherwise See them), ≤ 3 big choices (Screen guide · fields when > 0 · first non-whatnext question, else "What can you do?" where PayAI may act), ≤ 4 "Or ask" chips without repeats, no Explain button, promise under the card (Guide on only; Guide off unchanged). After a screen change the same card without the greeting. |
| S5 Looks | done | Cards white, 1 px #E4E1F2, radius 16, padding 14, 12 px apart; pill soft indigo → solid on hover, icon-only under 360 px; amber strip; fade-up 160 ms; reduced motion honoured. Drawer width / dock / phone sheet unchanged. libsass compiles all three files. |
| S6 Lesson mode + strip | done, 1 deviation | The lesson fills the body, the chat stays mounted and hidden (a typed draft survived — walked). "Ask a question" → chat + strip "Lesson paused · Step n of N · Continue"; Continue = same step, spotlight back. A walkthrough beside the drawer shows "Playing · step n of N · Stop" in the same strip. **Deviation:** Continue is a new act `c-lpresume`, not `c-lpback` as written — `c-lpback` is the lesson card's Back (previous step), so reusing it would move the lesson back a step. Arrows do not move a paused lesson. Escape order unchanged (menu → recording → lesson → close; walked). |
| S7 Words | done, 1 deviation | 19 new keys EN + VI in `docs/tutorial_poc/author/data.js`, regenerated with `gen_learn_data.py` (`--check` clean; `vi_VN.po` unchanged, C6). Retired (nothing references them): gSecScreen, gSecTasks, gSecUnderstand, gSecAsk, gNoTask, gLessonMap, gNoLessonMap, gHead, gShowGuide. `gOpenGuide` reworded "See the screen guide" / "Xem hướng dẫn màn hình" (the panel it named is gone). **Deviation:** Vietnamese `screenGuide` is "Hướng dẫn" (not "Hướng dẫn màn hình"): the longer word left no room for the place chip at 420 px. |

Retired act: `c-gmap` ("Open Help" in the old empty states — the spec makes those parts absent, so nothing drew it). Kept: the lesson row keeps "Open the lesson" beside "Start the lesson" (D4, today's Understand row).

## 2. Tests

Node (local, node 24; the same files run on the server through the Python wrappers):

| Suite | Before | After |
|---|---|---|
| T1–T10, T12 `pb_learn/tests/js/calm.test.mjs` (new) | — | **95 passed, 0 failed** |
| `guide_panel.test.mjs` | 117 / 0 | **127 passed, 0 failed** |
| `lesson_panel.test.mjs` | 113 / 0 | **118 passed, 0 failed** |
| `library.test.mjs` | 111 / 0 | **107 passed, 0 failed** (fold block replaced, see §3) |
| PayAI `client_fix` | 67 / **1 failed** | 67 / 1 failed — same pre-existing crash (`arrivalSuite crashed — Cannot read properties of null (reading 'lens')`), untouched code |
| PayAI `gaps_doors` / `onechat_oc2` / `onechat_oc3` / `onechat_rich` | 10 / 167 / 266 / 90 | 10 / 167 / 266 / 90, 0 failed |

Every new test was checked to FAIL on the old code (stash): calm.test.mjs crashes; test_payaicalm_p1 5 fail + 1 error.

Python source pins (T11–T13 + rails) `pb_learn/tests/test_payaicalm_p1.py` (new): offline **6 passed**.
Offline stub run of every test file in the three modules (`replay_tests.py` is stale, ledger C11): before **206 pass / 39 fail / 48 error / 313 skip**, after **identical** (the fails/errors are stub artefacts: model modules mocked).

T14 on the clone: see §2b.

### 2b. T14 on a throwaway clone (server `Payobook19v2`)

Clone `pcalm_p1`: `pg_dump payobook --exclude-table-data=hr_payslip_line` into a TEMPLATE database (hidden
from the live job runner and web), jobs / mail off, AI connection off and every `*api_key*` blank before
odoo-bin ran (checked: 0 / 0 / 0 / 0, aborts otherwise); staged from `git archive HEAD` (the three modules
first in a private addons path, plus JS-only manifest-less copies of five neighbours for the node suites,
C12); upgrade exit 0, 0 errors. Own ports 8411–8416. **Dropped afterwards: database, file folder, confs,
stage, units, tunnel and the throwaway login — checked.**

The suites ran in four chunks because another session's releases (00:33, 01:01, 01:04, 01:07, 01:19,
01:22 UTC) kill every `odoo-bin` on the box; a small driver waited for each release's DONE and retried.

| Chunk | Tests | Failed | Errors |
|---|---|---|---|
| pb_learn part 1 (20 classes) | 294 | 1 | 1 |
| pb_learn part 2 (17 classes, incl. TestPayaiCalmP1, the node wrappers) | 134 | 3 | 2 |
| /pb_payroll_ai_insights | 134 | 1 | 0 |
| /pb_payai_actions | 281 | 1 | 47 |
| **Total with P1** | **843** | **6** | **50** |
| **Same failing tests on the BASE code (`9a6d6789e`)** | 292 run | **6** | **50** |

**The 56 failing tests are exactly the same set on the base code and on P1: 0 new, 0 fixed.** What they are
(none in code this phase touched; P1 changed no Python):
- truth gate `TestGuideTruth.test_02` / `test_02b` and `TestLearnrevP4.test_c1` (practice copy) — the Learn
  manifests at this branch's base vs NEWER neighbour modules on the server (pb_govt_reports "Tax returns",
  pb_payruns, pb_contracts, pb_hr_payroll_vietnam): drift, **the truth gate is not at 0 errors on this branch
  vs the live neighbours** (it will be re-checked on the real deploy after the rebase onto 19.1);
- anchors registry `test_05_no_stray_anchors` — anchors added since in pb_payrun_wizard, pb_payslip_review,
  pb_contracts, pb_pay_delivery, pb_govt_reports, pb_approval_config (same drift);
- `TestComposer.test_03b` — a pin on pb_learn's own Python vs its code at base;
- `TestStatutoryRightNow.test_08`, `TestImportRightNow.test_06` — open `pb_statutory` / `pb_import` files
  beside pb_learn, absent from a partial stage (LR50/LR53);
- `test_egress::test_04e` — also fails offline on base;
- `TestPayaiFixClient.test_02` — wraps the node `client_fix` suite, whose 1 failure predates P1;
- 47 pb_payai_actions errors: 41 "PayAI is not configured" (AI connection off on the clone, LR17), 46 stub
  lambdas lacking the `on_date` argument the server's newer modules pass (overlapping), access errors on
  formula configs.
The P1 suite itself (`TestPayaiCalmP1`, incl. its node run) and every node wrapper (guide_panel, library,
lesson_panel) passed on the clone.

## 3. Old assertions changed or removed (with reason)

- `guide_panel.test.mjs` — section order / five section titles / "Ask is the sixth, under them" → card heads and "no Ask bar; `.lrn-guide` is the lesson pane only" (D1). "A folded section draws only its header" → removed (sections gone, S2). Empty states: "No walkthrough + Open the lesson map", "No lesson … map" → removed; T2 now asserts they are ABSENT (S3 rule). "Nothing live + fallback sentence", "No field cards" → asserted on a Right now / Fields card asked for anyway. Vietnamese section titles and `gSecAsk === "Hỏi"` → card titles (key retired). Drawer: `guideHTML` five sections → a pushed card; `COACH_ACTIONS has c-gsec / c-gmap` → asserted retired; `_toggleSection` → removed; `_notSureHTML` Guide checks → the opening card. Every other assertion (rows, buttons, actions, Access, Pay role card, Ask chips, finder, (i) injection) kept, ported to the card renderers.
- `lesson_panel.test.mjs` — "Understand offers Start the lesson" → the Screen guide card offers it; "only Understand stays open" → lesson in front, no strip; "the step card replaces the Understand body" → the lesson pane; "Leave restores the sections" → Leave returns to the chat. Added: pause / strip / arrows paused / Continue.
- `library.test.mjs` — `openHelper({guide})` asserts now land on cards; "header reads Guide · Component treatment" → always "PayAI" + the chip names the screen (S1); the 7-check fold block (fold on send, Show the Guide link, remembered per screen, next message, another screen, title opens while folded) → 2 checks that nothing folds and nothing is remembered (S2 retires the fold).
- `test_learnrev_p5.py::test_f_sources` — "while a conversation is live the Guide is capped under 50 %" (`'lrn-convo': state.convo`, `--lrn-guide-max ≤ 50`) → "no Guide above the chat at all; the only `.lrn-guide` is the lesson pane" (strictly stronger).
- `test_coach.py` / `test_onechat_ui.py` pin `get langLabel()` reading `state.lang`: getter kept (now names the language a flip goes to; the menu reads `state.lang` itself).

## 4. Browser walk (clone `pcalm_p1` of payobook on 127.0.0.1:8413 via ssh tunnel, QA user, Guide on)

Screenshots in `/private/tmp/claude-502/-Users-adity-Documents-GitHub-gitlocal/d53aec4a-cf8e-47c4-9d80-f526912cb449/scratchpad/walk/`.

| # | Result | Evidence |
|---|---|---|
| B1 header, no ASK bar, one scroll | **pass after fix** — order right, no ASK bar, exactly one scrolling element (`payai-embed-body`, measured); first run the chip read "On: R…" (fixed: 6 px gaps, then the pin-only chip) | p1_b1.png (before), p1_b1_fixed.png |
| B2 opening card | **pass after fix** — greeting, strip "1 thing needs you" = the board's one actionable row (18 drafts) with its own Open, 3 choices, 4 chips, promise below; first run the strip widened the card sideways (fixed: `minmax(0,1fr)`) | p1_b2.png |
| B3 pill → card, no duplicate, trail doors | **pass** — second press: still 1 card; "Next: Component treatment" chip opened Mapping › Component treatment; lesson buttons wrapped on two lines (fixed) | p1_b3.png |
| B4 Fields > 6 (Runs has 7; Component treatment here has 6) | **pass after fix** — 5 letters: focus stays, rows filter; scroll moved 1987 → 1682 because the stream shrank (fixed: the list keeps its height while a word is typed; re-measured 1987 → 1987); field opened with its full card; Watch this field started the walkthrough at that field's step | p1_b4.png |
| B5 Right now Show / Fix | **pass** — on scheme "Test G2": Show set "Needs your answer 1" on the board, the same card refreshed in place, still one Right now card | p1_b5.png |
| B6 typed question | **pass** — answer below, cards stay, one scroll, Jump to latest appears and works | p1_b6.png |
| B7 screen change | **pass** — Runs cards became "Screen guide: Runs" / "Right now: Runs" lines, no buttons | p1_b7.png |
| B8 lesson | **pass** — lesson fills the body, spotlight on the real card, Ask a question → chat + "Lesson paused · Step 2 of 10", draft "my half-typed draft" survived, Continue → step 2 with spotlight, → → ← moved correctly, Escape: menu first, then the lesson (drawer stays), chat back | p1_b8_lesson.png, p1_b8_paused.png |
| B9 walkthrough strip | **pass** — "Playing · step 3 of 8 · Stop", drawer open, Stop ends it | p1_b9.png |
| B10 menu | **pass (2 items not exercised)** — language flips header, opening card, guide cards, old answers and the divider; Dock ↔ Float at 1280; Clear conversation and Open practice mode work; arrows / End walk all items. Read answers aloud present but not toggled; Use my voice not offered to this user (voice not declined) | p1_b10_menu.png, p1_b10_vi_before_chipfix.png |
| B11 PayAI command | **pass** — "show the October run" card and a prepare plan (Do it / Open the run instead / Cancel) unchanged; Cancel → "Nothing was done" | p1_b11_b14_1280.png |
| B12 no PayAI group | **pass** — guide-only stream: same header, opening card, divider, cards, find box keeps focus, composer | p1_b12_no_payai.png |
| B13 Guide off | **pass** — pill gives the Explain answer, old opening card (banner above, "Not sure what to ask?"), no Dock item, no guide cards | p1_b13_guide_off.png |
| B14 390 px / 1280 docked | **pass** — nothing wider than the drawer, no sideways page scroll, pill fits; docked 420 px | p1_b14_390.png, p1_b14_390_fixed.png, p1_b11_b14_1280.png |
| B15 Vietnamese B1–B4 | **pass after fix** — all words Vietnamese; chip read "Đ…" (fixed, see S1/S7) | p1_b15_vi_header.png, p1_b15_vi_opening.png, p1_b15_vi_fields.png |

Console: clean of errors from this work. Only a pre-existing site-icon size warning (`brand_icon.png`), and 3 "connection reset" errors at 00:33–00:34 UTC that were the walk server being killed by another session's release (below), not the code.

Incident (not caused by this phase): at 00:33 UTC a Codex release (`pb_demo_portal`, normal tier) stopped the live service for 114 s and its script also SIGKILLed my walk server. I touched nothing live, waited for its DONE line, re-staged and restarted my own server. Ledger C14.

## 5. Guide switch on the served databases (read-only)

| Database | `pb_learn.guide_enabled` |
|---|---|
| payobook | True |
| payobook_template | True |
| rize | True |
| sudima | True |
| p0clone | not set (off) |

So everyone on payobook, payobook_template, rize and sudima gets the new calm card and Screen guide cards at ship; p0clone keeps the Explain behaviour.

## 6. Anchors moved

None. The removed header buttons (Explain, dock, language) carried no `data-coach` anchor; `helper-orb` and `helper-composer` are where they were (anchors.json unchanged).

## 7. Learn lessons, tours and words that describe the helper — P2 work list

No lesson step describes a part P1 removed. Accurate, but they could now teach the Screen guide pill:
- `stations/dashboard` lesson LW step 8 "PayAI is on every screen" (look: the PayAI button) and step 9 "Ask PayAI to do something, and read the plan first";
- `stations/payruns` lesson L2 step 10 "Or ask PayAI, and read its plan first";
- tour `sc_welcome` step `copilot` (anchor `helper-orb`).
Words still naming the old panel (chrome, EN + VI):
- `gOpenInGuide` "Open in the Guide" — the floating (i) card's footer (now opens the Fields card in the chat);
- `libGuide` "Guide" — the chip on Library rows;
- `swGuideTitle` "Guide panel and field cards" / `swGuideBody` — the switch in Learn › Settings;
- `capExplain` "Explain this screen: …" — the capability answer.
No practice-copy replica draws the drawer (engine/screens.js has none).

## 8. Design bar (1–5)

Hero moment **4** — opens with one sentence, the one thing that needs you and three choices; the guide drops in as a tidy card. Zero dead ends **4** — every card has loading / failed + Retry / absent parts; the opening card's strip ellipsizes a long row (the full text is one press away). Plain words **4** — short EN + VI; the person's first name is the FIRST word of their name, as specified, which for Vietnamese names is the family name ("Hi Nguyễn.") — see open items. Motion **4** — fade-up and one glow, nothing under Reduce motion. Concision **4**. **Weakest point:** after a screen change mid-conversation the full opening card (without greeting) appears again below the old turns; on a long conversation that is a lot of card for "you moved" — P2's "moved-screen choices" should shrink it.

## 9. New ledger rows

C9 (chat re-renders only on a prop change: fold card inputs into `chatPlace`), C10 (push cards only through the `openHelper` queue), C11 (`replay_tests.py` is stale), C12 (stage manifest-less JS-only siblings; `COPYFILE_DISABLE`), C13 (chrome lives in data.js), C14 (another session's release kills clone walk servers; restart after its DONE), C15 (walk server caches settings and groups; restart after a direct SQL change).

## 10. Commits (no push)

| Commit | What |
|---|---|
| `d3b061fe6` | Make the PayAI helper one calm chat: one header, no Guide panel, guide cards in the stream (S1–S4, S6; chat seams) |
| `aa7418ce4` | Style the calm helper: header pill and place chip, guide cards, opening card, status strip (S5) |
| `fea4319c7` | Add the calm helper's words in English and Vietnamese; retire the Guide panel's (S7) |
| `bc280e6b7` | Test the calm helper: cards, opening card, live vs old, menu, words, source pins (T1–T13) |
| `68aa6aeee` | Fix what the first browser walk found (chip width, sideways overflow, lesson buttons, divider, find-box scroll) |
| `cadd935f1` | Keep the screen's name readable in the helper's place chip, in both languages |
| (this report) | P1 report + ledger C9–C15 |

Deviation from §6's seven commits: header, split removal, cards, opening card and lesson mode share one
commit — their hunks interleave in coach.js / coach.xml and interactive staging is not available here.
The commits are only meant to ship together.

## 11. Open items / for Fable

1. **First name for Vietnamese users** (spec: first word of the name). "Chào Nguyễn." reads as the family name. Owner question: use the last word for Vietnamese names, or keep the spec?
2. Ship: tier normal (JS / XML / SCSS / static content, no Python model change). Changed modules: pb_learn (code, content, tests) and pb_payroll_ai_insights (chat js / xml / scss); pb_payai_actions has no change (its node suites were only run). Confirm with the dry-run diff. Rebase onto `origin/19.1` first: Codex released `pb_payroll_ai_insights` / `pb_payai_actions` at `3bcebfacc` and later commits; the chat file changes here are small (promise placement, `lastId`, three SCSS selectors).
3. P2 list in §7, plus: the moved-screen card (§8), the "Earlier" fold, the suggestion row (D3: never "Screen guide").
4. B10's Read answers aloud and Use my voice were present but not exercised in the walk.
