# PAYAI DESK P1 — the calmer Screen guide (build brief)

Read first, in this order: `PAYAIDESK_PROGRAM.md` (decisions, design bar, white-label rule), `PAYAIDESK_LEDGER.md`
(rules R1–R10, facts F1–F8 — do not work the facts out again), then open `docs/design/payai-desk-poc.html` in a
browser and study **Part 1, the "Proposed" drawer**. That drawer is the visual spec. Module in scope: `pb_learn`
(plus the two small additions in `pb_time_hub` named below).

## Goal
The Screen guide card in the PayAI drawer answers one question: "what can I do here, right now?". Everything that
exists today is kept, but folded. Done = the card matches the mock-up's structure on every screen that has a guide,
and the Time screen shows the full new experience (tab-aware, with a "needs you now" strip).

## Design (new card, top to bottom)
1. **Head**: screen name; when the inner tab is known, "Screen · Tab" (e.g. "Time · Timeline"). Keep the
   "Screen guide" aside.
2. **One line of purpose** (one sentence). Source order: new optional manifest key `line` (`{en,vi}`, about 10 words)
   → the current tab's line (`tabLine`, F3) → the first sentence of `purpose`. When the full `purpose` is longer than
   what is shown, a quiet text link "More" expands the full paragraph in place (and "Less" closes it).
3. **Needs-you-now strip** (amber, reuse `nowStripHTML`/`.lrn-nowstrip`, F2): shown only when `right_now` has
   actionable items. Text = the most severe item's text with its count; ONE button (the card's only solid primary)
   that runs that item's `action`. More than one item: "+n more" opens the existing Right now card (keep
   `nowLink` behaviour). No actionable items → no strip, no empty box.
4. **"What you can do here"**: at most THREE task rows. A row = number tile, task name, a short right-hand hint
   (first mode + minutes if known). Pressing a row expands it in place (only one open at a time, `aria-expanded`)
   to show one line of description (if the scenario has one) and its mode buttons (Watch / Practise / Do it live,
   existing `c-scenario` handling, F6). Mode buttons are OUTLINE buttons when the amber strip is showing; when
   there is no strip, the first mode button of the OPEN row is the one solid primary. More than three tasks: a quiet
   "Show all (n)" link reveals the rest in place.
   - **Only what I may do**: drop tasks the user cannot reach, using `reachable()` (F6). If that hides every task,
     hide the section.
   - **Only my tab**: tasks and fields may carry a new optional `tab` key in the manifest. When the current tab is
     known and an item has a `tab`, show it only on that tab. Items without `tab` always show.
5. **One quiet row of three folds** (text buttons, no fill; the open one gets the soft tint): 
   - **Lesson · n min** → folds open: lesson/station name, ONE button. If `doors.lesson` exists: "Start the lesson"
     (plays in the drawer); otherwise "Open the lesson". Never both (F7). Fix F7's mismatch: resolve the station
     from `doors.station`. Below it, when the station has them: "Common mistakes" (today under More).
   - **Fields (n)** → folds open a compact list: field name + its one plain line, filtered by tab. A last link
     "Open field help" keeps today's full Fields card (`c-gfields`) reachable.
   - **Where this fits** → the "You are here" trail (`trailHTML`) and, when present, "Words used here" (terms,
     today under More).
   Only one fold open at a time; pressing the open one closes it. A fold with nothing in it is not drawn (no
   Lesson button when there is no station, etc.). If none of the three has content, the row is not drawn.
6. Loading, failed (`gFailed` + `retry`) and "no guide for this screen" states stay, in the new look.

Nothing is removed from the product: More about this screen → split into the Lesson and Where-this-fits folds;
trail → Where this fits; Fields link → Fields fold; "What needs doing now" → the strip.

## Time screen (the showcase; `pb_time_hub`)
- Publish the inner tab for Timeline, Hours grid, Exceptions and Import with `setPlaceSub` the way Time clocks does
  (F4), so the head reads "Time · Timeline" etc. Do it so that tabs that do not publish keep working as today.
- Add `line` and `tab` keys in `pb_time_hub/learn_manifest.py` for the Time screen: a one-line purpose, and tag its
  six fields and its tasks with the tab they belong to (leave untagged what applies to all tabs).
- Add a `learn_right_now` provider for Time (F5): the number of days that still need fixing in the period the
  screen shows by default. REUSE the existing "to fix" count behind the path-to-payroll line on the Timesheets tabs
  (find it; do not write a second calculation). Its action opens the Exceptions tab. Text pattern (EN):
  "4 days need fixing this week" / singular "1 day needs fixing this week"; write the VI twin. If the count cannot
  be reused safely as the signed-in user, leave the provider out and say so in the report — do not guess.

## Files
In scope: `pb_learn/static/src/coach/guide_panel.js`, `coach.js` (only what the new card needs), `guide.scss`,
`pb_learn/models/learn_guide.py` (pass `line`, `tab`, description, minutes through), label keys via
`docs/tutorial_poc/author/data.js` + regenerate, `pb_learn/tests/**`, `pb_time_hub/learn_manifest.py`,
`pb_time_hub/static/src/js/time_hub.js` (publish the tab), the Time `learn_right_now` method.
Must not touch: `pb_payai_actions`, `pb_payroll_ai_insights`, `pb_helpdesk`, `pb_approval_config`, vendored
addons, `tools/`, `ops/`, `docs/` other than your report and `data.js`.
Out of scope: rewriting lesson or field wording (later stream); the opening card; the Desk (P2–P4).

## Numbered checks (the checker will run these)
1. On a screen with a guide: the card shows head, ONE sentence, tasks (≤3), fold row. No paragraph longer than one
   sentence is visible until "More" is pressed.
2. Exactly one solid primary button is visible in the card in each state: strip showing; no strip + a row open;
   no strip + no row open (then zero or one — say which you chose and why).
3. "Start the lesson" and "Open the lesson" never show together. The lesson opened is the `doors.station` one.
4. Each fold opens, closes on second press, and only one is open. Empty folds are not drawn.
5. A user without access to a task's screen does not see that task row.
6. Time screen: head shows the tab; on Timeline, fields/tasks tagged for Import or Time clocks do not show; the
   amber strip shows the count and its button opens Exceptions; with zero days to fix there is no strip.
7. A screen WITHOUT a manifest (reduced shape, F1) still renders a tidy card with no empty sections.
8. Guide switch off (C4): nothing breaks; behaviour as before.
9. Keyboard: every row, fold and button is reachable and shows focus; `aria-expanded` is right.
10. Node suites pass: `calm`, `calm2`, `guide_panel`, `field_help`, `lesson_panel`, `library`, `plainwords_p2b`
    (update the two that pin the old order, F8, and add cases for checks 2–5 and 7). `gen_learn_data.py --check`
    passes. Python tests written/updated for the new keys and the Time provider; run them if you can (R9).
11. No "Odoo", no emoji, no new colours; every new string has a VI twin.

Report: `docs/handovers/payaidesk/P1_REPORT.md` (R10).
