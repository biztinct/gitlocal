# PAYAI CALM — P1: one scroll, one chat (handover for Opus)

Read first, in this order: `PAYAICALM_PROGRAM.md` (decisions D1–D5, design bar, white-label rule — all binding),
`PAYAICALM_LEDGER.md` (C1–C8), then open `docs/design/payai-drawer-poc.html` in a browser and click through
**Option 1** — it is the visual spec (spacing, card shapes, wording length, the amber strip, the top pill).
Line numbers below are at `3bcebfacc` (this worktree's base). They are verified; do not re-derive, but do re-read
the few lines around each seam before editing.

Worktree: `/Users/adity/Documents/GitHub/gitlocal-worktrees/payaicalm`, branch `payai-calm`. Work ONLY here.

## 1. Scope

Today the drawer is a vertical stack of four things: header → Guide box (`.lrn-guide`, own scrollbar, up to 58 % of
the height) → a fixed "ASK" bar (`.lrn-gask`) → the chat (own scrollbar) with its composer. P1 makes it:
header → ONE chat stream → composer. The Guide's content moves into the stream as cards, on request.

**S1 Header** (`pb_learn/static/src/coach/coach.xml` 49–100; `coach.js` `headTitle` ~2709, `headHint` ~2720,
`menuHTML` ~3422, `toggleLang` ~3474, `_toggleDock` ~2555)
- Title is always the helper's name (`T("coachName")`, "PayAI"). Never "Guide · …".
- The place chip "On {screen}" always shows when `screenLabel` exists (drop the `!guideShown` condition, coach.xml 59).
  One line, ellipsis; full place ("Hub › Tab › Screen") as its tooltip.
- New worded pill **"Screen guide"** (`data-act="c-guide"`, book-open icon from the `lrn` sprite — the symbol exists in
  `pb_learn/static/src/journey/icons.xml`; check the Coach's own `IconSprite` carries it, add it if not). Shown when
  `covered || guideShown`. Behaviour: Guide ON → S3 guide card; Guide OFF → today's Explain path (`c-explain`).
- REMOVE from the header: the Explain icon button (71–74), the dock button (77–80), the language pill (81–83).
- "…" menu gains, at the top: a two-button language row (English | Tiếng Việt, the current one marked; pressing the
  other calls the existing `toggleLang`), and "Dock to the side" / "Float over the screen" (same visibility rule as the
  old button: Guide ON and window ≥ 1280 px — the old rule is CSS, `guide.scss` 473–476). Existing items stay as they
  are, in their order: Read answers aloud, Clear conversation, Open practice mode, Use my voice. Arrow / Home / End
  keys must still walk every item (`onMenuKey` ~1276).
- Final header, left → right: mark · "PayAI" · place chip · (spacer) · **Screen guide** · "…" · close.

**S2 Remove the split** (`coach.xml` 114–118; `guide.scss` 13–39, 416–431, 480; `coach.js` `_chatSent` ~2671,
`_guideKeptOpen` ~2683, `_showGuide` ~2693, `_sectionMemory` ~1950, `_rememberSections`, `_toggleSection` ~1972,
`guideHTML` ~1998)
- In normal use nothing is drawn between the header and the chat. Delete the "ASK" bar and its string use.
- Retire the fold machinery that only existed to make room: `gFolded`, "Show the Guide" (`c-gshow`), the
  per-screen "keep open" memory, the open/closed section memory, `--lrn-guide-max` and the `.lrn-convo` cap.
  `_chatSent` keeps its one remaining job (mark that a message was sent this open) if anything still reads it;
  otherwise remove it and its call in `guideArgs` (coach.js ~1049) — keep `guideArgs` returning the Guide's arguments.
- The `.lrn-guide` element survives ONLY for lesson mode (S6).

**S3 Guide cards in the stream** — three new turn kinds, rendered by `_turnHTML` (~2759) so both streams get them
(C3). Push them with the existing `_pushTurn` (~1086). Not stored on the server (no `rpc_note_turn`): after a page
reload they are simply gone — they are one tap away. Data comes from the already-loaded `this.state.guide`
(`_loadGuide` ~1892, `rpc_guide`); nothing new is fetched except the existing Right-now refresh.

New pure renderers in `pb_learn/static/src/coach/guide_panel.js` (node-testable, no component state), built by
REUSING the existing section bodies there (`screenBody` 211, `nowBody` 243, `fieldsBody` 298, `tasksBody` 335,
`understandBody` 357, `fieldCardHTML` 440) — refactor those into shared pieces rather than copying:

1. `gcard` — **Screen guide card** (`guideCardHTML(g, ui)`), top → bottom:
   - head: book icon badge · screen name (bold) · right-aligned small label "Screen guide";
   - the purpose sentence;
   - the "You are here" trail in one wrapped row: before chips (grey) → path chips → current (solid) → next (outline),
     same doors and tooltips as today, through `dropAccess` (C8);
   - "Show me how": one row per walkthrough with its three mode chips (Watch primary / Practise / Do it live) —
     exactly today's Tasks rows;
   - the lesson row: station name · "N min" · "Start the lesson" (today's Understand row);
   - a closed `<details>` "More about this screen" holding "Words on this screen" (glossary chips) and "Mistakes
     this prevents" — only when either exists;
   - footer links, only when they have something: "What needs doing now ({n})" → `c-gnow`; "Fields ({n})" → `c-gfields`.
   - States: loading → skeleton; load failed → the existing failure line with Retry; a part with no data is simply
     ABSENT — never print "No walkthrough for this screen yet", "No lesson for this screen yet", "No field cards…"
     or "Nothing live…" inside this card.
2. `gfields` — **Fields card**: head "Fields on this screen" + count; the find box above 6 fields; the rows; a row
   opens today's full field card inline (help, Choices, What it can say, How it is filled, Used by, If you change it,
   Watch this field, Was this helpful). Zero fields → the card is never offered (no link, no choice).
3. `gnow` — **Right now card**: head "Right now" + amber count; today's numbered list with Show / Fix / Open / Open
   run buttons and all of today's reason states + Retry. Pushing it re-reads the list (as opening the drawer does
   today); a Show/Fix refreshes it in place.

Rules for all three:
- **Live vs. old**: a guide-family turn renders live only while `turn.screen === state.screen` AND it is the newest
  turn of its kind. Otherwise it renders as one quiet line: icon · "Screen guide: {screen name}" (or "Fields: …",
  "Right now: …"), no buttons. So exactly one live copy of each exists.
- **No piles**: pressing the pill (or a link) when that kind's live turn is already the LAST turn in the stream
  scrolls to it and pulses it once instead of pushing a duplicate.
- **Stable DOM (C1)**: each live guide-family turn returns the same Markup object while its HTML is unchanged
  (`_stable("turn:"+id, html)`); typing in the find box must keep focus and the scroll position. The find box's
  in-place filter (`onGuideInput` ~2029, today bound with `t-on-input` on `.lrn-guide`, coach.xml 114) moves to a
  delegated `t-on-input` on the root `.lrn-coachhost`, acting only when the target is the find box.
- Every existing `data-act` inside the reused bodies keeps working through the root `onClick` (C2). The section
  toggle act disappears with the sections.

**S4 Opening card** (`_contextHTML` ~2860, the `guideShown` branch at 2868–2871; `_notSureHTML` ~2909; the promise
line is in `pb_payroll_ai_insights/.../ai_insight_chat.xml` 324–329)
With the Guide ON the opening card becomes, top → bottom (see the mock-up):
1. Greeting, two short lines: "Hi {first name}. You are on {screen}." / "How can I help?" (first name = first word of
   the signed-in user's name; no name → drop "Hi …." and keep "You are on {screen}.").
2. **Now strip** — ONLY when `actionable(guide) > 0` (guide_panel.js 103): zap icon · bold "{n} thing(s) need you"
   · the first actionable row's text on one line (ellipsis) · one button: with exactly 1 row that has a button → that
   row's own action; otherwise "See them" → `c-gnow`. Zero / no live list / still loading → nothing is drawn.
3. **Three big choices at most** (icon badge · title · ONE line of about 8 words · chevron):
   a. "Screen guide" — "What this screen is for, and how to use it" → `c-guide`;
   b. only if the screen has fields: "What do the fields mean?" — "{n} fields, each explained" → `c-gfields`;
   c. the screen's first suggested question that is not `whatnext` (→ existing `c-suggest`), sub-line "A common
      question here"; none → if PayAI may act: "What can you do?" — "Things I can do for you" (existing `c-say`).
4. "Or ask" — at most 4 quiet chips from what `_notSureHTML` builds today, minus whatever is already a big choice
   (remaining suggested questions, the two Guide-built questions, "What can you do?", "Let me practise this").
   The full-width "Explain this screen" button is gone (the pill and choice a replace it).
5. The promise line (today a banner ABOVE the card) moves BELOW the card as one small grey line. Text unchanged.
With the Guide OFF the opening card is unchanged (today's `_groundedHTML` … branch).

**S5 Looks** (`guide.scss`, `coach.scss`; `ai_insight_chat.scss` 958–1414 only if needed)
One scroll area. Cards: white, 1 px line, radius 16, padding 14, 12 px gap — match the mock-up. Use the colours already
in these files / `biz_theme/static/src/scss/vu_tokens.scss`; no new colour families, no gradients. New turns fade up
(the existing 160 ms). Honour `prefers-reduced-motion`. Pill: soft-indigo fill, indigo text and border, turns solid on
hover; at widths < 360 px it may collapse to its icon (keep `aria-label` and tooltip).
Drawer width, height, docking (420 px, page padding) and the phone bottom sheet are unchanged.

**S6 Lesson mode and the status strip** (`_lpHTML` ~2101, `startPanelLesson` ~2147, `_lpExit` ~2341, `_playing`
~2065, drawer class `lrn-lp-on` at coach.xml 47, `playingRow` guide_panel.js 328)
- While a lesson plays (`state.lp`), the `.lrn-guide` element shows ONLY the lesson card and takes the whole body.
  The chat stays MOUNTED but hidden by CSS (a draft or recording must survive; never unmount it).
- In lesson mode the header's pill is replaced by a text button "Ask a question" (`c-lpask`): the chat shows again,
  the lesson card hides, and a slim **status strip** sits under the header: "Lesson paused · Step n of N" +
  "Continue" (`c-lpback`) → same step, spotlight restored.
- Leave / Finish return to the chat as today. Keys unchanged (← → steps; Escape order at `_onKey` 626–689 — add
  nothing above "lesson playing" in that order).
- A walkthrough playing beside the drawer (today a "Playing · step N of M · Stop" row inside Tasks) shows in the
  same status strip: "Playing: {name} · step n of N" + Stop (the existing act). One strip at a time; a paused
  lesson wins.

**S7 Words** (`pb_learn/static/content/learn_content.json`, `chrome` block, lines 3–2148, EN + VI)
Add every new string in English and Vietnamese there; keep them short and plain (the reader runs payroll, not
software). Retire a key only when nothing else references it (grep the three modules + tests). Suggested English:
"Screen guide", "Hi {name}.", "You are on {screen}.", "How can I help?", "{n} thing needs you" / "{n} things need
you", "See them", "What this screen is for, and how to use it", "What do the fields mean?", "{n} fields, each
explained", "A common question here", "Things I can do for you", "Or ask", "Show me how", "More about this screen",
"What needs doing now", "Fields", "Ask a question", "Lesson paused", "Continue", "Playing", "Language".
If strings are generated into another file from this JSON, regenerate with the project's own tool and apply C6.

## 2. Binding non-goals
- NO server changes: no Python, no models, no RPC shapes, no stored fields, no router changes, no access rules.
- NO change to PayAI's safety behaviour or to the command cards (`pb_payai_actions`: plan, typed confirm, undo,
  audit line) — their restyle is P2.
- NOT in P1 (they are P2): folding history "Show again" rows into one "Earlier" line; a suggestion row above the
  typing box; fresh choices after a screen change; rewriting Learn lessons / tours that describe the helper.
  BUT every existing gate must stay green: if an anchor (`data-coach=…`) used by a lesson or the registry lived on
  something you remove, move it to the nearest equivalent new element and list it in the report.
- No change to the full-page PayAI chat, the launcher, moment cards, the (i) buttons on screens, voice, read-aloud.
- No lesson-wording work (D5). No new dependencies. No manifest version bumps. No push. No deploy. Never touch the
  live addons directory, the live databases or port 8069 (C5).
- "Screen guide" must not appear in any row above the typing box (D3).

## 3. Safety rails
- Guide ON and OFF both correct (C4). PayAI-group and no-PayAI-group streams both correct (C3).
- No door to Settings › Access anywhere in the new cards (C8).
- Everything user-supplied or content-supplied is escaped with the file's existing `esc()`; no raw HTML from data.
- No "Odoo" in any user-visible string (program doc). No emoji.
- An empty box is never drawn: a part with nothing to say is absent.

## 4. Tests (numbered; report each with counts)
Node (run the way `pb_learn/tests/js/harness.mjs` documents; extend `guide_panel.test.mjs`, add `calm.test.mjs`):
- T1 `guideCardHTML`, full data: purpose; trail order before → path → current → next; one row per walkthrough with
  three mode chips; lesson row; both footer links with counts.
- T2 `guideCardHTML`, nothing but a purpose: no walkthrough / lesson / more / footer parts, and none of today's
  empty-state sentences anywhere in the output.
- T3 loading → skeleton; failed → Retry control present.
- T4 Access filter: a before/next/path door into Settings › Access is dropped from the card (C8).
- T5 now strip: 0 actionable → no strip; 1 with a button → that row's action; 3 → "3 things need you" + `c-gnow`.
- T6 opening card: ≤ 3 big choices; the fields choice absent at 0 fields; no full-width Explain button; "Or ask" ≤ 4
  chips and none duplicates a big choice.
- T7 escaping: names / purpose / field text containing `<script>`, quotes and `&` are escaped in all three cards and
  the opening card.
- T8 fields card: 7 fields → find box present, 6 → absent; an expanded field contains the full field card parts.
- T9 live vs. old: a guide turn for another screen, or an older one of the same kind, renders as the one quiet line
  with no buttons.
- T10 words: every new `chrome` key exists in `en` and `vi`, non-empty, VI ≠ EN (brand words excepted); no "Odoo".
Python source pins (precedents: `pb_learn/tests/test_onechat_ui.py`, `test_learnrev_p3.py` — update, do not delete
coverage; list every changed assertion with its reason in the report):
- T11 `coach.xml`: no `lrn-gask`; header has `c-guide`; header has no `c-explain` / `c-gdock` / `c-lang` buttons.
- T12 menu builder offers both languages and the dock item.
- T13 SCSS: `.lrn-gask` and `--lrn-guide-max` gone; `c-gshow` and `gFolded` referenced nowhere in the three modules.
- T14 Existing suites: all pb_learn node suites, the PayAI node suites (`pb_payai_actions/tests/js`), the pb_learn /
  pb_payroll_ai_insights / pb_payai_actions Python suites on a clone vs. their known baselines (LR ledger), the Learn
  truth gate (0 errors) and the anchors registry. Recipe: `docs/handovers/learnrev/P4_HANDOVER.md` §4–5, LR17, LR26,
  PA37, PA38, PA50. Make your OWN throwaway clone (LR26), AI connection off on it (LR17), drop it and its filestore
  when done.

Browser walk (mandatory; on a walk server against your clone, never the live site; QA login per the LEARNREV
recipe; console must be clean; screenshot each step as `p1_b<N>.png` in your scratch folder and list them):
- B1 Pay runs board, Guide ON: header reads mark · PayAI · place chip · Screen guide · … · close; no "ASK" bar; inside
  the drawer exactly ONE element scrolls (assert it in the page).
- B2 Opening card: greeting; the now strip appears only when the board really has rows needing action and its count
  matches; ≤ 3 big choices.
- B3 Pill → guide card in the stream. Press again → no second card. Trail chips open the right places.
- B4 Fields card on a screen with > 6 fields (e.g. Component treatment): type 5 letters — focus stays in the box, rows
  filter, scroll does not jump; open a field; "Watch this field" works.
- B5 Right now card: Show / Fix filters the board; the card refreshes in place.
- B6 Type a question: the answer lands below; earlier cards stay; one scroll; "Jump to latest" behaves.
- B7 Change screen with the drawer open: the previous screen's guide card becomes the one quiet line.
- B8 "Start the lesson" from the guide card → lesson mode fills the body, spotlight right; "Ask a question" → chat +
  "Lesson paused" strip; Continue → same step; ← →; Leave → chat; Escape order intact; a typed draft survived.
- B9 Watch a walkthrough → "Playing" strip with Stop; the drawer stays open.
- B10 "…" menu: language flips everything (header, opening card, guide cards, old turns); Dock / Float at ≥ 1280 px;
  the four old items still work; arrow keys walk all items.
- B11 A PayAI command on the clone ("show the October run", then a prepare-tier plan → Cancel): cards unchanged.
- B12 A user without the PayAI group: same header, opening card, guide cards and composer in the fallback stream.
- B13 Guide OFF: pill → Explain answer; opening card as before; no errors.
- B14 390 px wide (phone sheet) and 1280 px docked: nothing overflows sideways; the pill fits.
- B15 Vietnamese pass of B1–B4.

## 5. Self-review (before reporting)
Re-read your diff against §1–§3 line by line; grep the three modules for every retired name; check that no test was
deleted to make a suite pass; score the result against the design bar (hero moment, zero dead-ends, plain words,
motion, concision) honestly, naming the weakest point.

## 6. Commits and report
Commits on `payai-calm`, explicit paths, small and by concern: (1) header + menu, (2) remove the split, (3) guide
cards + stable DOM, (4) opening card + now strip, (5) lesson mode + status strip, (6) words EN/VI, (7) tests.
End each message with `Co-Authored-By: Claude Opus <noreply@anthropic.com>` (use your real model name). No push.

Write `docs/handovers/payaicalm/P1_REPORT.md`: scope table (S1–S7 done / deviated + why); T1–T14 with counts and
pasted stats lines; every changed or removed old assertion with its reason; B1–B15 pass/fail with the screenshot list;
which databases have the Guide switch ON (read it, do not change it); anchors moved; `chrome` keys added / retired;
Learn lessons, tours and replicas that describe parts of the helper P1 changed (file + step) — the P2 work list;
design-bar self-score; new ledger rows (C9…); open items. Your final message to Fable = a short summary of that report:
what passed, what failed, deviations, and anything Fable must decide.
