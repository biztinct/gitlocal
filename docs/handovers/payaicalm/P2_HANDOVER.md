# PAYAI CALM — P2 handover: calm details and close-out

Read first, in this order: `PAYAICALM_PROGRAM.md` (decisions D1–D5, design bar, white-label rule — all binding),
`PAYAICALM_LEDGER.md` (C1–C15), `P1_REPORT.md` (what exists now), then the mock-up
`docs/design/payai-drawer-poc.html` (Option 1 is the visual spec; `helloHTML`, `go`, `.earlier`, `.old`, `.chip`).

State at start: branch `payai-calm` in this worktree, **already rebased by Fable onto `origin/19.1`** (tip
`f0c32fee6` = the P1 report commit). Do not rebase again unless a push by another session forces it at the end —
that is Fable's job. Same rails as P1: work only here, explicit `git add` paths, no version bumps, no push, no
deploy, never touch live addons / port 8069 / served databases; clone rules C5, C12, C14, C15.

**White-label rule (binding):** the word "Odoo" must never appear in anything a user can see (labels, tooltips,
placeholders, empty states, toasts, translations). Technical identifiers, comments and docs are exempt.

## 0. Scope and non-goals

In scope: S1–S7 below, in `pb_learn` (coach.js / guide_panel.js / coach.scss / data.js → generated content),
`pb_payroll_ai_insights` (only what a seam needs), `pb_payai_actions/static/src/scss/cards.scss` (S4, looks only).

Binding non-goals:
- No rewrite of lesson, coaching or field-help WORDING (D5). S6 touches only sentences that name a part the
  helper no longer has, or adds one sentence teaching the pill. Do not "simplify" anything else.
- No change to what PayAI can do, its tiers, plan/confirm logic, undo, audit, server routes, Python models.
- No new header controls. No second "Screen guide" anywhere near the typing box (D3).
- No change to Guide-OFF behaviour beyond what is stated (C4: every item must be correct ON and OFF).
- No version bumps, no push, no deploy.

## 1. Verified plumbing (do not re-derive; line numbers are post-rebase, ±10)

`pb_learn/static/src/coach/coach.js`
- `_turnHTML` ~2795–2880: one switch for every turn kind, used by BOTH streams (C3). The moved-screen context turn
  is drawn at ~2868: `this._contextHTML(Object.assign({}, opts, { moved: true }))`.
- `_contextHTML` 2946 → `_openingHTML` 2993 → pure `openingCardHTML(g, ui)` (guide_panel.js 545). Guide OFF goes to
  `_notSureHTML` 3023 instead.
- `get firstName()` 3011 — first word of the user's name (S5 changes it).
- History markers ("Show again"): drawn ~2884–2901 (`lrn-tagain`, `data-act="c-again"`, `T("showAgain")`),
  expanded in place by the handler documented at 1230 and 1668. These are the rows restored from earlier
  conversations: a label only, the answer re-fetched on demand.
- `_chipsHTML` 2932, `_suggestFrom`, suggestion pool at 1696 (`screenInfo.suggest` + `bundle.global_suggest`),
  `c-suggest` handler 1689.
- `chatPlace` 1873 — every input a live card draws from must be folded in here (C9).
- `_pushCard` 2065, queue via `openHelper({card})` 890–963 (C10).
- `helper` object 1012–1030 hands `contextHTML`, `chipsHTML`, `turnHTML` to the chat.

`pb_learn/static/src/coach/guide_panel.js` — pure, node-testable: `openingCardHTML` 545, `nowStripHTML` 504,
`askChips` 668, `quietLineHTML` 486, `MAX_BIG` 56, `MAX_ASK` 57, `dropAccess` 87 (C8).

`pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.xml` — embedded template from ~314
(stream + composer); the full-page chat's `payai-suggestions` at 112 is NOT the drawer and must not change.

Words: `docs/tutorial_poc/author/data.js` (`i18n.en` ~391–690, `i18n.vi` ~999–1270) → `gen_learn_data.py` →
`--check`; `vi_VN.po` must not change (C6, C13). Keys named in S6: `capExplain` 391/999, `gOpenInGuide` 629/1210,
`swGuideTitle`/`swGuideBody` 635–636/1216–1217, `libGuide` 688/1267.

Command cards: `pb_payai_actions/static/src/xml/cards.xml` + `scss/cards.scss` (+ `js/chat_patch.js`).

## 2. What to build

### S1 "Earlier" fold (history rows)
Today each restored history marker is its own row with "Show again", stacked at the top of the stream.
- When the stream starts with N ≥ 2 consecutive history markers, draw ONE centred quiet pill instead:
  clock-rewind icon + "Earlier · N answers" (`.lrn-earlier`, look = mock-up `.earlier`), `data-act="c-earlier"`,
  `aria-expanded`. Pressing it reveals the N rows in place (each: label, time on the right, pressing the row = today's
  `c-again` behaviour, answer drawn in place); pressing again folds them. N = 1 → keep today's single row.
- Fold state is per drawer session (not stored). A row whose answer is expanded keeps the group open.
- Implement as a pure grouping helper in guide_panel.js (e.g. `earlierGroups(turns)` → which turn ids fold) so both
  streams use it (C3) and node can test it. The chat stream iterates turns itself: add the seam the same way P1 added
  its seams (a helper method the chat asks per turn: hidden / group head), and fold whatever it reads into
  `chatPlace` (C9). No pile-up of DOM changes while typing (C1).
- Empty state: no history → nothing drawn (never an empty pill).

### S2 Suggestion row above the typing box
One single-line, sideways-scrolling row of quiet chips directly above the composer (mock-up `[data-chips]`,
`.chip`), in BOTH streams.
- Shown only after the conversation has at least one message from the person on this screen (before that the
  opening card already offers the choices — never both at once).
- Content, max 4, no repeats of the last question asked: this screen's own questions (`screenInfo.suggest`), then,
  where the person may act with PayAI, "What can you do?". **Never "Screen guide", never "Explain this screen"**
  (D3 — assert this in a test, EN and VI, Guide ON and OFF).
- Hidden while a lesson is in front, while recording voice, and when there is nothing to offer (no empty row).
  Hidden under 320 px of drawer height left for the stream (phone keyboard open) — measure, do not guess.
- Each chip = today's `c-suggest` send (label goes into the transcript). One line always; fade at the right edge
  when it overflows; keyboard: chips are in tab order after the stream, before the composer.

### S3 Moved-screen choices (P1's weakest point)
After a screen change mid-conversation P1 draws the whole opening card again. Replace with:
- the one-line divider "You moved to {screen}" (exists), then a COMPACT block: the amber now strip only when
  `actionable > 0` (same rule as the opening card), then at most 3 one-line choice chips: "Screen guide",
  "Fields ({n})" when n > 0, and the screen's first own question. No greeting, no big tiles, no "Or ask" row,
  no promise line. (Screen guide here is allowed: it is in the stream, not above the typing box.)
- Guide OFF: divider + the screen's first two questions as chips; nothing else.
- Moving twice without asking anything replaces the previous compact block (never two stacked "You moved" blocks
  with nothing between them). Moving back to a screen whose cards are in the stream follows P1's live/old rule.
- Pure renderer `movedCardHTML(g, ui)` in guide_panel.js; `_contextHTML({moved:true})` calls it.

### S4 Plan and receipt cards (looks only)
In `pb_payai_actions/static/src/scss/cards.scss` (and only class hooks in cards.xml if a selector is missing):
bring the plan card ("Do it" / typed word), the receipt ("Done" + Undo countdown + audit line), the blocked card
and the cancelled line into the same family as P1's cards: white, 1 px `#E4E1F2`, radius 16, padding 14, 12 px
apart, one primary button per card (`#5A4BB0`), secondary buttons quiet, the Undo timer as a thin quiet line, no
gradients, no emoji, Lucide icons only. No text, logic, or structure change; every existing node suite in
`pb_payai_actions/tests/js` must pass untouched. Compare against the mock-up's `CARD.send` / `CARD.done` /
`CARD.blocked`.

### S5 Greeting name
`firstName`: when the helper language is Vietnamese OR the person's name contains a Vietnamese-only letter
(ăâđêôơư or any tone-marked vowel), use the LAST word of the name (Vietnamese given name); otherwise the first
word. Empty / one-word names unchanged. Pure function `givenName(name, lang)` in guide_panel.js + tests
("Nguyễn Văn An" → "An"; "Ash Mehta" → "Ash"; "Nguyen Van An" with lang vi → "An"; with lang en → "Nguyen";
"  " → "" and the greeting then drops the name: "Hi. You are on Runs.").

### S6 Words that still name the old panel, and teaching the pill (EN + VI, data.js)
- `gOpenInGuide` → "See all fields in PayAI" / "Xem tất cả trường trong PayAI".
- `swGuideTitle` → "Screen guide and field cards" / "Hướng dẫn màn hình và thẻ trường"; `swGuideBody` → say that
  it adds the Screen guide button to PayAI (what each screen is for, what needs you right now) and an (i) on each
  column. Two short sentences.
- `capExplain` → "Screen guide: what this screen is for and what its numbers mean." (VI equally short.)
- `libGuide` stays "Guide" (it labels a kind of Library row, not the panel) — leave.
- Lessons: add or adjust ONE sentence each, no other rewording — dashboard lesson LW step 8 (mention the
  "Screen guide" button at the top of PayAI), tour `sc_welcome` step `copilot` (same). Leave LW step 9 and payruns
  L2 step 10 as they are (still true). If a lesson step's anchor or "look" target must change, record it in the
  report; none is expected.
- Run the generator, `--check`, the vi guard (C6), and the Learn truth gate + anchors registry check on the clone
  (the branch is now rebased, so both must be at their `origin/19.1` baseline — compare with the base, report
  the numbers).

### S7 Left over from P1
- Exercise in the browser: "Read answers aloud" toggled on and off (the menu item changes state, no console error —
  do not need to hear it), and "Use my voice" on a user who is offered it (if no user on the clone is offered it,
  say exactly why in the report). No voice consent card may appear (standing ruling).
- P1's B-walk regressions: re-run B1–B15 briefly after S1–S4 (they share the stream).

## 3. Tests (numbered; every new test must FAIL on the pre-P2 code)

Node, new file `pb_learn/tests/js/calm2.test.mjs` (wrapped by a Python test like P1's):
- T1 `earlierGroups`: 0 / 1 / 2 / 5 leading markers; markers after a real turn are not grouped; expanded row keeps
  the group open.
- T2 Earlier pill HTML: count, `aria-expanded`, EN + VI, no pill for N < 2.
- T3 suggestion row: absent before the first message; ≤ 4; excludes the last asked; **never contains Screen guide /
  Explain** in EN, VI, Guide ON, Guide OFF; absent in lesson mode; absent when nothing to offer.
- T4 `movedCardHTML`: no greeting / tiles / promise; ≤ 3 chips; now strip only when actionable; Guide OFF variant;
  Access targets filtered (C8).
- T5 two moves without a message → one compact block.
- T6 `givenName` cases above + greeting without a name.
- T7 words: the new / changed keys exist in EN and VI, none contains "Odoo", old sentences gone.
- T8 Python source pin: cards.scss has no `gradient`; no user-visible "Odoo" in the files this phase touched.
- T9 all P1 + older suites: calm 95, guide_panel 127, lesson_panel 118, library 107, PayAI node suites (client_fix
  keeps its 1 known failure) — unchanged or changed with a listed reason.
- T10 clone run of the three modules' Python suites: compare failures with the `origin/19.1` base on the same
  clone; 0 new.

Browser walk on your own throwaway clone (C5, C14, C15), Guide ON unless stated, screenshots to the scratchpad:
- W1 fresh user with ≥ 3 earlier answers: one "Earlier · N answers" pill; open, press a row, answer appears; fold.
- W2 ask one question → suggestion row appears, one line, no Screen guide chip; press a chip → it is asked.
- W3 change screen mid-conversation → divider + compact choices; change again → still one block.
- W4 a prepare command and a decide command: plan card, typed word, receipt with Undo, cancel; blocked card.
- W5 Vietnamese: W1–W3 words; greeting uses the given name for a Vietnamese-named user.
- W6 Guide OFF: W2, W3.
- W7 no PayAI group (guide-only stream): W1–W3.
- W8 390 px wide and 1280 docked: nothing overflows sideways, suggestion row scrolls, composer never covered.
- W9 S7 items; P1 B1–B15 quick regression; console clean.
Clean up the clone, its filestore, confs, units, tunnel and any login; verify and say so.

## 4. Self-review and report

Self-review the diff against §0 non-goals, C1–C15, D1–D5, the design bar (score 1–5 per line as P1 did) and the
white-label rule. Commit per feature (S1, S2, S3, S4, S5+S6 words, tests, walk fixes), explicit paths, messages in
plain imperative English ending with the co-author line used in P1's commits.

Write `docs/handovers/payaicalm/P2_REPORT.md` with: scope table (done / deviation + reason), test numbers before /
after, old assertions changed with reasons, walk table W1–W9 with evidence, truth gate + anchors numbers vs base,
changed modules list and suggested release tier, lessons/tours changed (ids), new ledger rows (add them to the
ledger as C16+), open items. Report anything not run as NOT RUN with the reason — never as passed.
