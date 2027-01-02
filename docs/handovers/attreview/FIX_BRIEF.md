# ATTREVIEW-FIX: two faults on the portal Attendance review screen

Worktree: `/Users/adity/Documents/GitHub/gitlocal-attreview` (branch `attreview-fix`, from `origin/19.1`).
Work only here. Do not commit, push, deploy or start other agents.

## Goal

Fix two faults the owner reported on the live portal screen "Attendance review"
(module `pb_me_attendance_review`, tenant sudima, Timesheets tab):

1. **Choosing November 2026 replaces the whole Timesheets panel with the red text
   "Cannot set properties of null (setting 'checked')" and a "Try again" button.**
   December works.
2. **The date button at the top right (shows "December 2026", calendar icon, chevron)
   often needs several clicks before the calendar opens.**

## Verified facts (do not work these out again)

- All front-end code is one file: `pb_me_attendance_review/static/src/review.js` (1,920 lines),
  styles `static/src/review.css`, server data `review.py` / `sheet.py`.
- `updateSelection()` at `review.js:1779-1796`. Line 1791 does
  `el.querySelector("input").checked = on;` for every `[data-day]` element. If any
  `[data-day]` element has no `<input>` inside it, this throws exactly the reported error.
  Line 1784 (`.allready`) cannot be null because it iterates a NodeList.
  So fault 1 = some row drawn by `drawSheet()` (ends at `review.js:1769`) carries `data-day`
  but no checkbox input for certain November data. Find which row shape and why
  (e.g. a status/branch that renders no checkbox, or a non-row element carrying `data-day`).
- The calendar is drawn by `drawCal()`; the top-right button and its open handler are in the
  same file (search `showMonths`, `applyCal`, `closeD`, and where the period button is rendered).
  Likely causes to check for fault 2: the button being re-rendered while data loads so the
  click lands on a replaced node; an outside-click / pointerdown closer firing on the same
  click that opens it; the click handler bound to an inner span/icon only; the open being
  blocked while a fetch is in flight.

## What to do

1. Find the real cause of each fault by reading the code. State the cause with file:line.
2. Fix the cause, not only the symptom. For fault 1 also make `updateSelection()` safe against a
   row without an input (null guard) so one odd row can never blank the whole panel again.
3. Keep changes small and inside `pb_me_attendance_review`. Match the file's existing style.
4. Bump the module version in `pb_me_attendance_review/__manifest__.py` (patch level).
5. If you add or change any text a user can see: very easy English, provide the Vietnamese
   twin through the file's `t(en, vi)` helper, and **the word "Odoo" must never appear in any
   user-visible string** (technical identifiers are untouched).

## Out of scope / must not touch

- No redesign, no new features (a separate mock-up covers that).
- No other module. No data changes. No server or database access. No release.

## Checks (number them in your report)

1. `node --check pb_me_attendance_review/static/src/review.js` passes.
2. A small throwaway node/jsdom-free reasoning test or a written trace showing: with a row that
   has `data-day` and no input, `updateSelection()` no longer throws.
3. Written trace of the click path for the date button, showing why one click now always opens it.
4. `git diff --stat` shows only files under `pb_me_attendance_review/`.

## Report (300 words or fewer)

Cause of each fault with file:line, what you changed, the result of checks 1–4, anything
you could not prove without a running system.
