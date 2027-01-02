# PAYAI DESK P4 report (`pb_helpdesk`; not item 8 or check 7)

**For the Desk builder**
- `openDesk(url, path, onUnavailable, {text, payai: {case_id, record, found, tried: ["…"], conversation: [{who, text}]}, pictures: [{blob, label, note}]})`. Pass only what the person saw.
- After saving, the frame posts `{type: "pb-desk-created", case_id, reference, reply}`. Check BOTH `event.origin === window.location.origin` AND `event.source === frame.contentWindow`, then call `rpc_step`.
- Override `pb.desk._desk_support_note(case_id, uid)` (`case_id` is an integer). Check the case belongs to `uid`.
- `data-payai-desk` keeps Desk buttons out of pictures.

**Fix round 1:** markup cleaning, frozen copy while saving, Remove / Put back, listener comment. Messages with two or more images show thumbnails.

**Round 2 (D7)**
- **Stored:** new field `pb.desk.ticket.payai_support`, closed to every user (`NO_ACCESS`), in the database where the ticket was raised. Needs upgrading everywhere.
- **No relay:** tickets are never copied. The main site reads the client database live.
- **Read:** only the support inbox (`_team()`: main site, platform system administrator). The module sends no e-mail.
- **Limit of D8:** a client login with full system rights (`base.group_system`) can write server code that reads it; I proved this. The Tenant administrator role cannot. Check live client logins before release.
- Remove also stops the support note. A reply to an open ticket carries none.
- "Already tried" hides when empty. The record moved to "Included automatically".

**Run:** 19 tests, 0 failed. Two local databases as client and main site: requester, HR lead, Tenant administrator and system administrator saw nothing in payload, screen or direct calls; support saw the card, EN and VI. Copies dropped.

**Not run:** server clone, Safari/Firefox, touch, screen reader, the real Desk override. Round 2 pictures were not looked at (viewer failed); layout was measured only.

**Open:** other Helpdesk screens are English only; `HELP_DESK.md` says "Hide details".

**Self-score: 8.5/10**
