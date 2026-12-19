# PLAINWORDS — P1b handover: every field reachable at its label

Read first: `PLAINWORDS_PROGRAM.md` (tone B is now decided — D4), `PLAINWORDS_LEDGER.md` (W1–W12), `P1_REPORT.md`
(what exists, how the clone walk is run), `P2A_REPORT.md` (the other 78 fields' text and its "unsure" / "wrong
existing text" lists). Branch `plainwords` now holds P1 + the merged P2a text: 99 fields on 14 screens all carry
`plain` / `example` / `note`.

**White-label rule (binding):** "Odoo" never appears in anything a user can see.

## Why this phase
The owner chose "point at a label and the help is there". P1's walk found that many fields get NO marker because
the label on the screen does not read exactly like the manifest's `column` (on Pay runs only "Net pay" is marked;
"Contract" on People never was). A field with help that cannot be pointed at fails the brief. P1b makes every
field that is visible on its screen reachable by hover, on all 14 screens.

## Scope
S1 **Targets.** Extend the finder (`field_info.js` `findHeader` / `injectInfo`) with two optional manifest keys,
passed through `_field_cards`:
- `labels`: extra spellings the on-screen label may use, `[{'en': …, 'vi': …}, …]` (e.g. the card says "Net" where
  the column is "Net pay");
- `target`: a CSS selector (resolved inside the field's `anchor` element(s), or document-wide when it starts with
  `:root `) for the element that IS this field on screen when no words match — a stage chip, a warning line, a
  button, a KPI tile. The marker and hover attach to that element; the (i) is appended only where it cannot break
  the element (never inside an `<input>`, never a second `<button>` inside a button — use the existing
  span-with-role rule; for a tiny chip, mark the chip itself hoverable and put no (i) inside).
A field may repeat on screen (one per card / row): mark EVERY visible instance (cap 60 per field; cheap, idempotent,
re-run by the existing observer; measure the injection cost on Pay runs with 54 cards and keep a run under 8 ms).
No product template edits (W1): if an element cannot be selected without one, use the nearest stable class and
record it; if truly impossible, list it.
S2 **All 14 screens.** For each of the 99 fields: open the screen on the clone, find where the field shows, add
`labels` / `target` / fix `anchor` in that module's `learn_manifest.py` until the marker appears and the card opens
on hover, in English AND Vietnamese UI. Screens: payruns, runpayroll (every wizard step, including after a file is
added: "What should these values do?", Coverage, Need review), employees, and the 11 P2a screens (approval matrix,
clocks, Home, the formula studio screens, filings, import, pay, payslips, records, statutory, time). Target: every
field that is visible in a normal state of its screen is reachable; the report lists each field as reachable /
reachable only in state X / not on screen (why).
S3 **`?` goes back to PayAI.** Owner-side default (Fable): `?` opens PayAI everywhere, as before P1. "Show all
help" keeps its item in PayAI's "…" menu, and gains a ONE-TIME hint: the first time a person lands on a screen
that has field help, a small quiet toast near the first marked label says "Labels with a dotted line have help.
Point at one." with "Got it" (stored per user in localStorage, try/catch; never again after dismissal or after the
first card they open). EN + VI in data.js. Remove the "Press ? …" conflict from W4; update the tests.
S4 **Small fixes.** (a) Drop `fill` from the two date fields (the example dates go stale); keep their
`example_short`. (b) `TestPayaiCalmP2.test_09` pins `_movedHTML()` — update the pin to today's call
(`_movedHTML(opts || {})`), it has been failing on 19.1 since `60ffe0885`. (c) The (i) on the two disabled People
tiles: hover works; make sure a keyboard user can reach the card too (focusable marker), or say why not.
(d) P2a "unsure" items you can settle by looking at the running screen on the clone: settle them and correct the
text (EN + VI, tone B); leave the rest listed.

## Non-goals
No rewriting of lessons or answers (P2b). No new help for forms without manifests (P3). No change to the card's
layout, the pin, the line under the box, or PayAI. No version bumps, push, deploy or rebase. Guide switch off ⇒
nothing appears.

## Tests
- T1 finder: `labels` match; `target` resolves inside the anchor and `:root`; several instances all marked; cap;
  idempotent; a chip target gets no nested button; removed when the field list changes.
- T2 `_field_cards` passes `labels` (both spellings) and `target`.
- T3 a Python test that every one of the 99 fields has an `anchor` or `target`, and that the truth gate still
  prints 99 / 99 coverage.
- T4 `?` opens PayAI again; the hint shows once, not after dismissal, not with the Guide off.
- T5 all older suites (field_help 145, calm 95, calm2 109, guide_panel 127, lesson_panel 118, library 107, PayAI
  node suites) unchanged or changed with a listed reason; clone run vs base: 0 new failures; `test_09` now passes.
Browser walk (own throwaway clone, C5/C14/C15, W8): for EVERY screen, a table row per field: marked? card opens on
hover? (EN, and VI spot-checked on at least 4 screens); plus 390 px touch on Pay runs and Run payroll; Pay runs
with all 54 cards: no visible lag, injection time measured; sorting / pressing the marked elements still works
(W2); console clean. Clean up and verify.

## Report
`docs/handovers/plainwords/P1B_REPORT.md`: the 99-row reachability table, tests before / after, deviations with
reasons, measured injection time, settled / still-unsure text items, changed modules, new ledger rows (W13+).
Commit per screen group with explicit paths; messages end with
`Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
