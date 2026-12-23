# PAYAI DESK P4 independent check

**Must fix**
1. `pb_helpdesk/desk.py:50-54` `plain()`: the server's markup removal can be bypassed. Control and half characters are removed after the tag patterns run. Posted over HTTP, `<\u0001img src=x onerror=alert(1)>` was stored as `<img src=x onerror=alert(1)>`; `\u0000` and `\ud800` do the same. Fails check 5. No script ran: the form, ticket and picture viewer escape it. Done: remove those characters after `unescape` and before the tag patterns; test all three cases.

**Should fix**
2. `desk.js:546,818`: Undo and Clear all stay active while Done saves, and smaller-size passes re-read the live canvas. With a very noisy picture, Done then Undo showed "1 area blacked out" over an uncovered area. Done: disable the tools while saving, or encode a copy.
3. `desk.js:855`: "You can change anything before sending." is untrue. The PayAI card, including the conversation, cannot be edited or removed. Done: correct the sentence or add Remove.
4. `desk.js:457`: old messages with two images now show thumbnails; check 6 says unchanged. Done: accept it, or limit it to new tickets.
5. `report.js:8` tells the Desk builder to check only `event.origin`. Done: also ask for `event.source`.

**Checks**
- 1, 2, 3, 4, 8: pass, except findings 2 and 3. The stored file has black pixels; four pictures sent, a fifth could not be added; a portal employee sent a ticket.
- 5: fails on finding 1. Server limits hold: 5 first files 403, 3 reply files 403, image over 2 MB or 16 MP 400, payload over the cap 413. Nested and huge values are dropped or cut. Other company: 403/404. Access rules unchanged.
- 6: card and pictures pass on the requester's view; see finding 4.
- 9: no "Odoo", emoji, customer name, version bump or stray files. "Hide details": internal docs only.
- `routes.py`, `desk.html`: correct and minimal. Prefill and message are same-origin only.

**Run:** `pdesk_p4c` (copy of `ts_s5_walk`), port 18961, `-i pb_helpdesk --test-tags /pb_helpdesk`: 12 tests, 0 failed. Plus hostile tests and Chromium at 1440 px. Copy dropped.

**Not run:** support team's inbox, phone width, contrast, keyboard, Vietnamese on screen.

**Verdict: FIX FIRST** (finding 1).
