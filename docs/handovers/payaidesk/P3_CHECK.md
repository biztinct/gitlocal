# PAYAI DESK P3 + P2 fix round 3: independent check

Local copy (dropped), real HTTP, Chrome at 1440 and 1270. Paths: `pb_payai_desk/static/src/`.

## Findings
1. **WRONG (must fix): the `other` road shows a fix and a settings screen while a case is open.** `js/desk_chat.js:73,89`; same in `js/desk_coach.js:208` (read only).
   Waiting request 3413, typed "How do I change who approves this request?". Answer: "In Settings › Approvals › Approval Matrix… Publish this route", with "Show me" and a solid "Practise this". CHANGE_D7 asks for this hand-over, but it breaks "never sent to a settings screen".
   *Done:* with a case open, such an answer becomes the ticket offer; or the owner accepts it in writing.
2. **WRONG: list buttons go out of sight after the first press.** `scss/desk.scss:132`. Time off list, 1440, drawer docked: 1,029 px wide in 776; all 4 buttons off screen.
   *Done:* the button stays at the visible right edge.
3. **WRONG: no dots after row 80.** `js/desk_rows.js:15,23`. "Show 60 more" gave 120 rows; 81–120 were never asked about.
   *Done:* ask for the rest in batches of 80 or fewer.
4. **MINOR: two solid "Raise a ticket" buttons in view** after two set-up answers. `js/desk_cards.js:139`.
   *Done:* only the newest is solid.
5. **MINOR: memory.** Look cards keep their row (`js/desk_case.js:158`); after leaving Approvals, 5,317 dead elements were still held.
   *Done:* drop `el` when the case ends.
6. **MINOR:** two new `:has()` rules (`scss/desk.scss:187,336`), against T14. *Done:* use classes.

## Builder's open list
Half-over button, and drawer over buttons below 1280: acceptable. Sideways scroll: fix (2). English status in Vietnamese: acceptable for now (`inbox_facade.py:707` skips the existing translation).

## Sound
- **D7, `setup`:** illegal keys added to a live reply never reached page, state or storage. Pre-fill held only what was seen.
- **Off / failing rpc:** no buttons or watcher, one status call, no error box; row HTML restored exactly. Portal refused.
- **Cost:** 60 rows, one `rpc_spot`; none on scroll.
- **Message check:** correct; same-window forgery ignored live, the rest by code and node test.
- **XSS:** markup showed as text everywhere tried.
- **Look:** lowest contrast 6.2; keyboard works.
- **Small edits:** minimal, allowed. No version bumps.
- **Brief items 1–10:** built, gaps above.

## P2 round 3
- **1, 3 fixed** over rpc: the record's company decides; a switched-off approver gives a soft `setup`, the fix only in the note.
- **4, 5 fixed** by code and tests.
- **No new sudo or leak.** Desk off does reveal "gone" or "no access"; ordinary reads already do.
- **Many at once:** 14 parallel asks passed (no AI). Forced collisions return a database error; by code, the screen says "That did not work. Try again."

## Tests
Server 99/99. Desk node 71/71: real code, but not row drawing, pictures or the live listener. Red: `lesson_panel`, `client_fix` (reported), `pb_ess_workforce` `clock` (unreported, untouched here).

**Not run:** real AI, Vietnamese, 768 px, no-chat drawer, server clone.

**Verdict: FIX FIRST (1, or the owner's written acceptance). Fix 2 and 3 before release.**
