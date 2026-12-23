# PAYAI DESK P4 — the ticket hand-over (build brief)

Read first: `PAYAIDESK_PROGRAM.md` (D5!), `PAYAIDESK_LEDGER.md`, `FACTS_SCREEN_AND_TICKET.md` (F25–F27),
`P3_REPORT.md`. Then play the ticket part of `docs/design/payai-desk-poc.html` (run the story, press "No, still
wrong"; press "Black out an area"; press "Create ticket" to see what support receives).

## Goal
When the Desk cannot solve it, **Add Ticket** opens already filled in: the question, what PayAI Desk found, what
was tried, the conversation, and the pictures taken along the way. Pictures go as seen; the user can remove any
or black out any area. Support reads one ticket and has the whole case.

## Design (`pb_helpdesk`; the Desk side in `pb_payai_desk`)
1. **Pre-fill hook** (F25): `openDesk(url, path, onUnavailable, prefill)` stores `prefill` on the frame element;
   `desk.js start()` reads it. Shape: `{text, payai:{case_id, record, found, tried:[…], conversation:[{who,text}]},
   pictures:[{blob, label, note}]}`. No prefill → today's behaviour, unchanged.
2. **Add Ticket with a prefill**: "What went wrong?" holds `text` (editable). Under it a read-only block
   **What PayAI Desk found** (Record, What PayAI Desk found, Already tried as a numbered list, and a fold "The
   whole conversation (n messages)"). A small tag "Filled in by PayAI Desk" in the header.
3. **Several pictures, for every ticket**: replace the single screenshot with a list (up to 4). Each row:
   thumbnail, label, note, **Black out an area**, **Remove**. "Take screenshot" and "Upload image" add to the list
   until 4 ("You can add up to 4 pictures."). Under the list one quiet line: "Pictures are sent as you saw them,
   so support can find the cause faster. Black out anything you do not want to share." NO automatic hiding (D5).
4. **Black out an area**: the existing editor's mask tool (F26) presented as in the mock-up: opens the picture
   large; drag to black out; **Undo**, **Clear all**, **Done**; a count line ("2 areas blacked out" / "Nothing
   blacked out yet"). The button today called "Hide details" is renamed "Black out an area" everywhere. Keep Crop.
   Blacked-out areas are burned into the picture that is sent (flattened, as today) — never sent as a layer.
5. **Sending**: pictures as JPEG, longest side ≤1600 px, each ≤350 KB, so four fit inside the existing payload
   limit (F27) — do not raise the payload limit. Server: allow up to 4 files on the FIRST message of a ticket;
   keep every other limit. Add ONE whitelisted context key `payai` (dict of plain strings and lists of strings;
   cap each string at 600 chars, the conversation at 30 lines, the tried list at 20; strip markup). After a
   successful create the Desk calls `rpc_step(case_id,'ticket', <ticket reference>)`.
6. **Support view** (`detail()`, F27): beside the context card a **PayAI Desk found** card (found, already tried,
   conversation fold) and all pictures as thumbnails that open large. Tickets without `payai` look as today.
7. Screenshot code: exclude the PayAI drawer and Desk buttons from "Take screenshot" pictures too (F26).
8. The Desk side: `payai_desk.openTicket()` builds the prefill from `rpc_case` + the pictures in memory, and
   after success shows "Ticket <reference> created. You will see the reply in Helpdesk." with an "Open Helpdesk"
   outline button; the "Add a ticket" links for that case disappear.

## Files
In scope: `pb_helpdesk/static/src/{report.js,desk.js,desk.css}`, `pb_helpdesk/models/desk.py` + `controllers`
only for item 5, `pb_helpdesk/tests/**`, `pb_payai_desk/static/**` for item 8, VI strings. Must not touch:
anything else.

## Numbered checks
1. Add Ticket opened from the Helpdesk menu (no prefill) works as before, now with a picture list (0–4).
2. Opened from the Desk: text, found block, tried list, conversation fold and the pictures are there before the
   user types anything. Everything is editable/removable; nothing is sent until "Create ticket".
3. No automatic blurring or hiding anywhere. Black out an area: draw 2, Undo → 1, Clear all → 0, draw 1, Done →
   the thumbnail shows it; the stored picture has it burned in (check the saved file, not the screen).
4. Four pictures of a busy 1440 px screen send successfully; a fifth cannot be added; an over-size upload gets a
   plain message.
5. Server: `payai` context is stored trimmed and markup-free; an over-long or wrong-typed `payai` is cut or
   dropped, never an error; >4 files on the first message or >2 on later ones are refused as today; another
   company's user cannot read the ticket (existing rules unchanged). Tests in `pb_helpdesk/tests`.
6. Support view shows the PayAI card and all pictures; an old ticket renders unchanged.
7. The case shows state `ticket` with the reference; no second ticket can be made for the same case from the chat.
8. Works for an employee-portal ticket too (no Desk there): picture list, Black out an area.
9. No "Odoo", no emoji, VI twins, contrast ≥4.5:1, keyboard reachable (the black-out tool may stay pointer-only,
   but Remove is the keyboard alternative — say so in the help line for screen readers).

Report: `docs/handovers/payaidesk/P4_REPORT.md` (R10).
