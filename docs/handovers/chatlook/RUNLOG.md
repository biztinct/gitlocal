# CHATLOOK run log

| # | Task | Who | Model, effort | Start (Sydney) | Finish | Checked | Sent back |
|---|---|---|---|---|---|---|---|
| 1 | Map chat styles and chart | Finder | Haiku 5.5, low | 30 Dec 10:35 | 10:36 | read by orchestrator | - |
| 2 | C1 look + live chart (front end) | Codex | gpt-6.2-sol, medium | 30 Dec 10:38 | 10:44 | Opus 5.5 medium (new agent): SEND BACK, 8 findings | Round 1: flipped-chart hover and ticks, Desk shadow, full-page link, pie separators, shortcuts, multi-set label, odd data, time series |
| 3 | Server: bar kind + people link | Orchestrator | Fable 5.2 | 30 Dec 10:40 | 10:47 | gpt-6.3-astra high read-only: SEND BACK (label-based lookup ambiguous, weak tests) | Reworked to department ids (drilldown_keys) |
| 4 | C1 round 1 fixes | Codex (same session) | gpt-6.2-sol, medium | 30 Dec 10:51 | 11:00 | Opus 5.5 medium (new agent): SEND BACK, 2 medium + 2 low | Round 2: time contrast under par-split, more time shapes, colour guard, link wording |
| 5 | Server round 2 | Orchestrator | Fable 5.2 | 30 Dec 11:03 | 11:08 | gpt-6.3-astra high: SEND BACK (role check, employee read access, slim domain, key bound, real prompt test) | All done; 14 tests |
| 6 | C1 round 2 fixes | Codex (same session) | gpt-6.2-sol, medium | 30 Dec 11:08 | 11:11 | Opus 5.5 medium (new agent): PASS | - |
| 7 | Server round 3 check | - | gpt-6.3-astra high read-only | 30 Dec 11:08 | 11:11 | SEND BACK; orchestrator's ruling: findings 1-2 are behaviour that existed before this work (chart names under a division limit; query_for_message has no role check) and are noted privately, 3 accepted (link is about the department's people whatever the bar measures), 4 one test added | - |
| 8 | Browser walk (local, 1920 px) | Walker | Sonnet 5.5, medium | 30 Dec 11:16 | 11:23 | look, chart, facts, dialog, report row PASS; Escape closed the drawer, names shortened with room to spare; phone width NOT done (viewport would not shrink) | Fixed by orchestrator (coach.js rung, width-based names), re-walked 11:28: PASS |

Tests at the end: 14 chatlook + 42 report Odoo tests pass on local rk_t1; node 33 + 9 pass. pb_learn TestAssets.test_01 fails on screens.js, a file this work does not touch.
Open: phone-width walk; people link walked only by tests (no AI key locally, so no department chart in the browser); link absent on charts restored from history.

## CHATFOLLOW — four older chat faults (owner 30 Dec: "Fix them next")

| # | Task | Who | Model, effort | Start (Sydney) | Finish | Checked | Sent back |
|---|---|---|---|---|---|---|---|
| 9 | Locate the four faults | Finder | Haiku 5.5, low | 30 Dec 11:44 | 11:45 | read by orchestrator | - |
| 10 | Keep the report turn after reload; 'Z' on saved times; full-page height; no provider name | Orchestrator (brief would have been longer than the change) | Fable 5.2 | 30 Dec 11:52 | 12:04 | gpt-6.3-astra high read-only: SEND BACK (late answer could re-adopt a cleared chat; ConcurrencyError swallowed; node test expectations) | fixed |
| 11 | Confirm check | - | gpt-6.3-astra high read-only | 30 Dec 12:05 | 12:10 | three fixes confirmed; two more: a chat cleared while the report is made got its turn back; saved line not translated | fixed (fresh-cursor look before saving; python PO markers), tests s25, s26 |

Checks: Odoo tests on local rk_t1 — 14 chatlook + 20 engine + 27 store pass; node 33 + 9 pass. Chrome on the local copy at 1920 px: turn and Open button survive a reload on the full page and show in the drawer, Open reopens the report, times show the local hour, the page ends inside the window (948 of 968 px), sidebar reads "Assistant / PayAI", no console errors. Server test copy 30 Dec 12:09: upgrade 0 errors, styles build with the new height rule, a report made as a test user left its two chat rows; copy removed.
Open: phone width not walked; a retry after a lost answer can leave the same pair twice.
