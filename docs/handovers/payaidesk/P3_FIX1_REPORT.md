# P3 fix round 1 — report (nothing committed)

1. **No set-up from PayAI while a record is open.** Done, both streams. Signal: the lesson's key, on a list of 47 everyday lessons (also walkthroughs, screens, controls); anything unlisted, or new, is held back. Paragraphs naming a settings screen are dropped. PayAI's own words: shown only for pay figures or its action cards, after a strict word check; its how-to becomes the checked lesson or a ticket. Unprovable cases say "I am not sure", not "set-up change". Recorded as unsolved.
   **Known misses:** set-up advice inside a figures answer in words not on my list; a refused PayAI reply stays in saved history; "Screen guide", "Open the lesson" and buttons on older PayAI cards are not filtered.
2. Row buttons stay in view; PayAI's button moves left while the Desk is on.
3. Dots for every loaded row, 80 at a time.
4. Only the newest "Raise a ticket" is solid.
5. Kept row dropped; both `:has()` rules gone.
6. Escape or X returns focus to the row button, else the switch.
7. "Ticket #1 raised", "View ticket" (opens the ticket list), quiet "Raise another ticket". Remembered per browser.
8. Three wordings done, EN and VI.
9. Vietnamese statuses fixed in our module.

**Tests:** Desk node 139/139 (was 71). Server 101/101 (was 99). pb_learn node: all pass except `lesson_panel` (1, known); `client_fix` (1, known).

**Chrome, 1440 and 768:** no row button off screen or under PayAI's button, no sideways page scroll; everyday lesson shown, "change the approval path" refused; one solid button; focus returned; tickets raised and remembered; 96 rows, 92 dots; no console errors.

**Not run:** real AI replies, no-PayAI drawer in Chrome (node only), Vietnamese in Chrome (server only), phone width, server clone.

Test copy, screenshots and scratch removed.
