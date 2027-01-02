# ATTREVIEW-V2 Phase 1 — report

Worktree `gitlocal-attreview2`, branch `attreview-v2`. Nothing committed, pushed or deployed.
Only `pb_me_attendance_review/` changed (plus this report). Module 19.0.1.2.0, `review.js?v=4`, `review.css?v=3`.

## Built (against the brief)

**3.1 Board home.** First load = Timesheets tab, period = `session.today`, Day mode. Filter row card: date box
(prev / label + "Today" tag, opens the existing calendar dialog on one click / next), Day | Week | Month, team
picker, search, "Back to today" (only when something differs from today/all teams/no search/no counter). Arrows step
by mode (month → month, otherwise by the period length). Old header date/team buttons removed. Four tabs kept
(order Timesheets, To review, Waiting, Reviewed). Board and lists keep separate periods (`boardPeriod`,
`listPeriod`); the first visit to a list tab uses the old "month of the first open record" rule. On the board the
list-tab counts show the period those tabs will open with. Yellow backlog line (status 0, team filter, dated before
today, N dates) with "Show them all" → To review, earliest open date → today. Counters Needs review / Ready to
confirm / Waiting / Confirmed (toggle filter) + progress ring card. "Repeated issues" kept in the table toolbar.
The one search box now serves board and lists (the inbox keeps only its issue-filter button).

**3.2 Rows.** Mock-up grid rows (`.drow`, not `.row`, which is a shared utility class). Whole row clickable, Enter
opens. check/wait rows with a review record → drawer; others → existing day summary dialog. One-click Confirm with
Undo toast; Reopen on confirmed rows (+ Undo). Tick boxes, "Select all ready (N)", dark batch bar → existing
`askDays()` dialog → toast with Undo. Late tag only when `ded > 0`. Paging 50.
Dropped from the row: the "OT approved" column (not in the mock-up; still in the day summary dialog).

**3.3 Calendar** for Week/Month/custom range (default Calendar), sticky name column, glyphs, date header → Day,
legend, 50 people + more, counters dim squares (opacity .22). Phone: grid scrolls inside its card.

**3.4 Drawer.** `displayDay()` renders either layout (`drawerOpen`); no detail logic duplicated. All role actions,
validation and stale guards unchanged. Verdict by kind (+ "Clocked in N min after the shift started" from the
preview for shift-kind days), big timeline with planned shift, three tiles, rules box, collapsed "How counted" and
"Clock records (n)", reason chips + text, sticky footer (Skip · hint · actions). Prev/next/Skip walk the board's
`check` rows; save → toast → next check row, else close and reload the board once. Esc, scrim, ←/→. Background is
`inert` while open; focus returns to the row. Board suggestions (`row.suggest`) still prefill the times, with the
same estimate note as before.

**3.5 Rules.** Drawer box from `preview` (`late`, `step`, `steps`, `pol`, `cat`); sentence follows the engine:
without "pay the missed minutes" the minutes between shift start and clock-in are not paid and the step's hours are
taken off the time worked; with it the late minutes are credited. "Rules" dialog lists, per policy on screen, worker
and manager steps (confirmed steps only — the calculator refuses unconfirmed ones) and each shift's unpaid breaks
and overtime boundary. No allowance rule.

**3.6 Server.** `_list` split into `_flags(team, within, excused)`; `timesheets` and `confirm_days` bound all
history/queue/roster lookups to the rows in range, `_pb_excused_dates()` once. Rows gain `late`, `ded`, `pol`,
`cat`; response gains `rules`. New `unconfirm_days` (same scope/locking as confirm; locked → clear error; team
manager only own; manager any; deletes only the current-signature confirmation; logged to the server log — the
module has no other history for confirmations). Exempted from the 24,000-char cap like `confirm_days` (cap 25,000
items) so Undo of a large batch works. Client caches the sheet by `from|to` (team filtering is client-side, so team
is not part of the key); reloads only on a new period, Refresh, or after a drawer save.

**3.7** Quick guide rewritten (EN + VI). Versions bumped.

## Checks
1. `node --check` OK. 2. `py_compile` OK.
3. Local copy, throwaway DB `attreview_test` (dropped afterwards):
   `pb_me_attendance_review: 16 tests 8.50s 4634 queries` / `0 failed, 0 error(s) of 14 tests`.
   Five new tests. **Setup change:** the existing `setUpClass` failed locally before any test ran (leave-approval
   hook made the portal supervisor an internal user); setup now passes `leave_manager_id=False`.
4. Handler script: 69 called names, none missing (`rotate` = SVG transform, allow-listed).
5. No "Odoo" in user-visible strings; 439 `t()` calls, all with a Vietnamese twin.
6. Only `pb_me_attendance_review/` in `git diff --stat`.

Chrome (local, demo data): 1440, 768, 390 px — no sideways page scroll; confirm/undo/reopen, rules dialog, drawer
save → next day, Esc, Vietnamese, no console errors. Contrast of muted/pill/tag text 5.1–7.3:1.

## Not verified
Real tenant volumes and speed; team-manager (portal) login in Chrome; approve/publish/return from the drawer.

## Lessons
No lesson describes this screen (two "Duyệt chấm công" mentions in `pb_learn` refer to back-office attendance approvals).

## Owner decisions
1. Undo/Reopen deletes the confirmation (no on-screen trace). Keep, or record it in history?
2. The "OT approved" column left the board rows (mock-up). OK?

## Checker fixes (round 2)
1. Failed batch Confirm: error text + "list has been refreshed, choose again", `sheetDirty`, board reloads
   (review.js ~2400-2410). New quiet icon button "Refresh the list" in the board toolbar → `refreshBoard()` (~1977, ~2060).
2. Rows carry `mine` (sheet.py:203); Reopen shown/allowed only for `hr() || r.mine` (review.js 2144, 2360);
   local confirm sets `mine` (2310). Tested in `test_unconfirm_days`.
3. Owner decision: no history for Undo/Reopen. Model note rewritten (sheet.py:23-25).
4. Rules dialog: "On a normal working day: normal time up to X, and time after HH:MM counts as overtime. On a rest
   day or public holiday, all time worked counts as overtime." (engine.py:54: non-weekday kinds are all overtime).
5. Undo never dropped: `runUndo()` waits while busy, showing "Undoing…" (review.js ~2580).
6. Esc in a drawer field only leaves the field; Esc elsewhere closes (review.js ~2553).
7. `sheetError` removed. Script `?v=5`.
8. `test_row_shows_late_deduction`: clock-in 15 min late → row ready, late 15, ded 240.
Tests (fresh `attreview_test`, dropped): `pb_me_attendance_review: 17 tests 9.05s 4852 queries` /
`0 failed, 0 error(s) of 15 tests`. Not re-checked in Chrome.
