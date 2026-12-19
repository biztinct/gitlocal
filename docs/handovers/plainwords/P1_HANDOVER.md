# PLAINWORDS — P1 handover: the hover card, the example line, the pin

Read first: `PLAINWORDS_PROGRAM.md` (decisions, wording standard, white-label rule, design bar — all binding),
`PLAINWORDS_LEDGER.md` and the ledgers it names, then OPEN the mock-up `docs/design/field-help-poc.html`
(Option 1 = the card; Option 2 = the line under the box; Option 3 = what the pinned side panel looks like).
`docs/handovers/payaicalm/P1_REPORT.md` + `P2_REPORT.md` show how tests and the clone browser walk are run
(server alias `Payobook19v2`, throwaway clone, staging, ports, tunnel, clean-up) — reuse that recipe.

**White-label rule (binding):** "Odoo" never appears in anything a user can see. Technical identifiers exempt.

## 0. Scope and binding non-goals
In scope: S1–S7, in `pb_learn` (field_info.js, guide_panel.js, coach.js, guide.scss / coach.scss, learn_guide.py,
tests), the three sample manifests (`pb_payruns`, `pb_payrun_wizard`, `pb_people` `learn_manifest.py`), and words in
`docs/tutorial_poc/author/data.js` (chrome block → regenerate, C13).

Non-goals:
- No rewriting of any other screen's fields, any lesson or any answer (P2). No help for forms without a manifest (P3).
- No edits to product templates (W1). No change to PayAI's layout (PAYAI CALM D1–D4) or to what PayAI can do.
- No new server routes or models. No version bumps, no push, no deploy, no rebase.
- The Guide switch `pb_learn.guide_enabled` gates everything here exactly as it gates the (i) today (C4): OFF ⇒
  nothing new appears.

## 1. Verified plumbing (do not re-derive; ±10 lines)
- `pb_learn/static/src/coach/field_info.js` (411 lines): `HEADER_SEL` 26, `findHeader` 59, `injectInfo` 91 (appends a
  `.lrn-i` button inside the header; idempotent; span-with-role inside a clickable tile), `InfoLayer` 163
  (MutationObserver, 120 ms debounce), card singleton `ensureCard` 213 (`.lrn-fieldcard`, role dialog),
  `closeFieldCard` 231, `dockWidth` 246 (PayAI docked = body `.lrn-docked` + ≥ 1280), `place` 254 (below → above →
  beside), `openFieldCard(btn, card, {watch, onAction})` 296 — opens on CLICK only today, `install` 330 (outside
  click closes, Escape closes first with stopImmediatePropagation, glossary and field card never together, scroll
  re-places, resize closes), `markFeedback` 396.
- `pb_learn/static/src/coach/guide_panel.js`: `fieldCardHTML(card, {footer, watch})` ~685 — ONE renderer for the
  floating card and the expanded row of the PayAI Fields card; `fieldLine`, `fieldMatches`, `fieldsCardHTML`.
- `pb_learn/static/src/coach/coach.js`: `InfoLayer` created ~2788, `_openFieldCard(key, btn)` ~2796,
  `_fieldAct(kind, key)` ~2803–2820 (`guide` → opens the PayAI Fields card on that row; `watch` → starts the
  walkthrough at that field's step; `up` / `down` feedback).
- `pb_learn/models/learn_guide.py`: `FIELD_ATTRS` 91, `_field_cards(man, lang, missing)` 398–455 builds each card
  (`key, column, columns, anchor, if_changed, derived, values, filled_by, used_by, field, type, label, help,
  choices[{value,label,when}], source_*`); `text(v, lang)` picks the language.
- Manifests: `<module>/learn_manifest.py` `MANIFESTS[screen]['fields'][…]`; sample screens and keys —
  `payruns`: stage, net, gross, people, balance, unsourced, waiting_on_you;
  `runpayroll`: scheme, batch_name, date_from, date_to, pay_data_mode, coverage, need_review;
  `employees`: not_ready, ready_share, headcount, running, expiring, wage, contract_button.
- Truth gate: `pb_learn/tests/guide_truth.py` + `test_guide_truth.py`; client tests `test_guide_client.py`, node
  suites in `pb_learn/tests/js/` (`guide_panel.test.mjs`, `calm*.test.mjs`).
- Styles: `.lrn-i` guide.scss 749, `.lrn-fieldcard` 770.

## 2. What to build

### S1 New content keys, end to end
Per manifest field, all OPTIONAL, each `{'en': …, 'vi': …}`:
- `plain` — what it is / what it is for (may hold blank-line-separated paragraphs);
- `example` — the worked example; `example_short` — ONE line for under the box (falls back to nothing, never to a
  truncated `example`);
- `note` + `note_kind` (`'mistake'` → heading "Common mistake", `'know'` → "Good to know", `'do'` → "What to do");
- `values_when` `{value: {en, vi}}` for derived fields (what each value means; non-derived fields keep
  `choices_when`);
- `fill` — a literal example value for "Use the example" (plain string, same in both languages; only meaningful
  where the header belongs to an editable control).
`_field_cards` passes them through (`plain`, `example`, `example_short`, `note`, `note_kind`, `values[].when`,
`fill`). Truth gate: a key that is present must have BOTH languages non-empty and must not contain "Odoo";
`note_kind` ∈ the three values. Add a NON-failing coverage line to the gate's output: fields with / without
`plain` + `example` per screen (P2 will drive it to 100 %).

### S2 The 21 sample fields
Put tone **B** from `sample_text.json` (`fields[screen][key].B`: plain, example, choices, note_kind, note) into the
three manifests as `plain` / `example` / `note` / `note_kind` / `values_when` (or `choices_when`). Write
`example_short` yourself for the fields whose header belongs to a control (runpayroll: scheme, batch_name,
date_from, date_to, pay_data_mode) — one line in the same register, e.g. "1 Dec 2026, the first day you are
paying for". Write the Vietnamese for all of it yourself to the D3 standard (natural everyday Vietnamese, same
examples, đồng amounts unchanged, names kept). List every Vietnamese text in the report appendix so Fable can
review it. This content is provisional (tone pick pending): keep it a data-only change.

### S3 The card (one renderer, new order)
`fieldCardHTML` draws, in this order, omitting any part that has no content (never an empty box, never an empty tab):
1. head: the column name; pin (floating card only); close;
2. `plain` (paragraphs) — if absent, today's lead (`help` / `filled_by`) so cards without new text look as today;
3. the amber **Example** box (`example`);
4. tabs (segmented, keyboard arrow keys, the first available one open): **Choices** (values / choices with their
   "when" text) · **What it changes** (`used_by` labels + `if_changed`) · **Where it comes from** (`filled_by`,
   source values) · the note tab named by `note_kind`. With only one tab's worth of content, draw it without a
   tab strip;
5. actions: **Use the example** (S5; only when it can act), **Show me** (the existing `watch` action when a
   walkthrough step exists; otherwise scroll the anchor into view and pulse it once), **Ask PayAI** (the existing
   `guide` action: opens PayAI on this field's row — relabel only), thumbs feedback as today.
In the PayAI Fields card's expanded row the same renderer runs without pin / close / Ask PayAI.
Look: mock-up `.hc` — white, 1 px `#E4E1F2`, radius 16, padding 14, soft shadow, 160 ms fade-up, width ≤ 372 px,
never wider than the viewport minus 24 px; dark-on-light only where the app is (no theme work).

### S4 Opening it: hover, focus, tap
- The header that holds an (i) gets the class `lrn-hl`: faint dotted underline, `cursor: help`; the (i) stays
  (subtle; full strength on hover / focus; always visible on touch screens and when "show all help" is on).
- **Hover intent**: pointer resting on the header (or its (i)) for 320 ms opens the card (80 ms when a card is
  already open and the pointer moves to another header). It stays open while the pointer is over the header, the
  card, or travelling between them (320 ms grace). Leaving both closes it, unless pinned. Hover never moves focus.
- **Click** on the (i), **Enter / Space** on it, and **tap** on touch open it as today (toggle). A click on the
  header's own words still reaches the header (W2). **Escape** closes first (existing rule kept).
- One delegated `mouseover` / `mouseout` pair on `document` (capture) — no per-header listeners. No hover logic on
  touch-only devices (`matchMedia('(hover: none)')`).
- Placement: prefer BELOW THE FIELD'S CONTROL when the header labels a control (so the box being typed in stays
  visible), else the existing below → above → beside rule; never over PayAI when it is docked (`dockWidth`).
- A walkthrough spotlight, a lesson in front, or the glossary card showing ⇒ hover does not open (no pile-ups).

### S5 The line under the box, and "Use the example"
For a field card whose header labels an editable control (`<label for>` / a control inside or directly after the
header's block — write one pure `controlFor(header)` and test it):
- on focus of that control, when the card has `example_short`, insert ONE line after the control
  (`.lrn-egline`: bulb icon, "Example: …", a "What is this?" link that opens the card for that field); remove it
  on blur (not while the pointer is on it or the card is open from it). It must not resize the control or break
  the wizard's layout at 390 px. Never more than one line on the page.
- "Use the example" appears on the card only when `fill` is set AND the control is editable and empty-or-default;
  it sets the value through the control's own events (input + change, so the screen's own code reacts) and shows
  a toast "Filled in: …". If the control cannot be set safely (custom widget), do not offer the button.

### S6 The pin
- Pin (floating card head): keeps the card open — outside clicks, scroll and hover-out no longer close it; it
  follows hover / focus to other fields (content swaps, no flicker, C1); Escape or the pin again releases it.
- ≥ 1280 px wide AND PayAI not docked: a pinned card docks as a side panel on the right (`.lrn-fc-docked`, 360 px,
  full height under the app's top bar, the page content shrinks the way `lrn-docked` does it — reuse that
  mechanism, body class `lrn-help-docked`), with "Previous field" / "Next field" (order = the screen's field
  list, only fields whose header is on screen) and the field highlighted on the page (`.lrn-hl-on`).
- PayAI docked, or docking while pinned: the help panel gives way — it becomes a floating pinned card (D2). Under
  1280 px: floating pinned card only.
- Pin state lives for the page session only; a screen change releases it. Decide dock-or-float in one pure
  function (`helpDockMode({width, payaiDocked, pinned})`) and test it.

### S7 "Show all help", words
- `?` (when focus is not in a text box, no modifier keys) toggles a light on every header that has help
  (`body.lrn-help-all`: tinted pill behind each label, (i) full strength). The same toggle is an item in PayAI's
  "…" menu ("Show field help" / "Hide field help"), Guide on only. A screen change turns it off.
- New chrome words EN + VI in `data.js` (C13): Example, Choices, What it changes, Where it comes from, Common
  mistake, Good to know, What to do, Use the example, Show me, Ask PayAI, Keep open, Previous field, Next field,
  What is this?, Filled in: {v}, Show field help, Hide field help. Retire `gOpenInGuide` if nothing uses it.

## 3. Tests (every new test must FAIL on the pre-P1 code)
Node, new `pb_learn/tests/js/field_help.test.mjs` (+ Python wrapper like the calm suites):
- T1 `fieldCardHTML` order and absence: all parts; no `plain` (today's lead shows); no example (no box); one tab's
  worth (no strip); note kinds → headings; EN + VI; escaping; no "Odoo".
- T2 tabs: only tabs with content; first one open; arrow keys.
- T3 hover intent with fake timers: 320 ms open, 80 ms switch, grace into the card, leave closes, pinned stays,
  touch-only ⇒ no hover, blocked while a lesson / spotlight / glossary is up.
- T4 W2: a click on the header's words is not swallowed; the (i) press is.
- T5 `controlFor`: label-for, wrapped control, adjacent control, none; `example_short` line: one at a time,
  removed on blur, absent without the key.
- T6 "Use the example": offered only with `fill` + editable control; fires input + change.
- T7 `helpDockMode`: every combination; PayAI docking releases the dock; screen change releases the pin.
- T8 `?` key: toggles; ignored in a text box / with modifiers; Guide off ⇒ nothing.
- T9 placement: below the control when there is one; never under docked PayAI; inside the viewport at 390 px.
Python:
- T10 `_field_cards` passes the new keys in the asked language; absent keys ⇒ absent / empty, no error.
- T11 truth gate: a one-language key fails; "Odoo" in a new key fails; bad `note_kind` fails; coverage line printed.
- T12 the 21 sample fields each have `plain`, `example`, `note`, `note_kind` in EN + VI; the five control fields
  have `example_short`.
- T13 older suites unchanged or changed with a listed reason (guide_panel, calm, calm2, lesson_panel, library,
  PayAI node suites; `client_fix` keeps its 1 known failure); clone run of the touched modules vs the base on the
  same clone: 0 new failures.
Browser walk on your own throwaway clone, Guide ON unless stated, screenshots to the scratchpad:
- W1 Pay runs: hover "Net pay" → card with meaning, example, tabs, actions; move into the card; leave → closes.
- W2 the header still sorts / filters / presses as before; the KPI tiles on People still act on click.
- W3 pin at 1440 → docks right, follows hover, Previous / Next; open PayAI docked → help floats; close PayAI.
- W4 Run payroll: focus "From" → the example line; "What is this?" → card below the box; "Use the example" where
  offered, value really set and the wizard reacts.
- W5 `?` lights every label with help on all three screens; the PayAI "…" item does the same.
- W6 PayAI › "What do the fields mean?" → an expanded row shows the same new text.
- W7 Vietnamese: W1, W4, W6.
- W8 390 px (touch emulation): tap opens, no hover, nothing overflows, line under the box fits.
- W9 Guide OFF: no underline, no hover, no line, no `?`.
- W10 a walkthrough / lesson in front: hover does nothing; Escape order unchanged; console clean throughout.
Clean up the clone, filestore, confs, units, tunnel, logins; verify and say so.

## 4. Self-review, commits, report
Self-review against §0, the ledgers, D1–D5, the design bar (score 1–5 per line) and the white-label rule. Commit
per feature with explicit paths (content keys + gate; sample content; card; hover; line + fill; pin; show-all +
words; tests; walk fixes), messages ending with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
Write `docs/handovers/plainwords/P1_REPORT.md`: scope table (done / deviation + reason), tests before / after, old
assertions changed, walk table with evidence, coverage line, the Vietnamese appendix, changed modules + release
tier, new ledger rows (W4+), open items. Anything not run is reported NOT RUN with the reason.
