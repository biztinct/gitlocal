# PAYAI DESK P3 report (the Desk on screen)

**Changed** (versions not bumped, no new stored fields; server code untouched)
- `pb_payai_desk`: all of `static/src`, `tests/js/desk.test.mjs`; manifest gains assets and depends `pb_learn`, `pb_hub`.
- `pb_learn`: `coach.js` (Time recount), `guide_tab` test, content JSON (one note, from `data.js`).
- `pb_approval_config`: the two attributes in `inbox.xml`.

**Run**
- Node: Desk 71/71, `guide_tab` 36/36. All other suites as before: only `lesson_panel` and `client_fix` red.
- Server (`pb_payai_desk`, `pb_learn`, `pb_approval_config`): 743 tests, 25 red, none in the Desk. The same 25 fail on the code before P3.

**Seen in headless Chrome, local copy, HR lead**
- 1440: switch on, stuck request, reason, Raise a ticket, form filled (question, reason, conversation, two pictures), Create, confirmation; `rpc_case` says `ticket`, reference 1. Also at 768 in Vietnamese.
- Answer case: facts, No (offer), Yes (ends); both recorded.
- `other`, ✕, second row, closed drawer, reload, keyboard, time off list and form, Guide off, drawer without PayAI chat, portal (no switch).
- No row moved at 1440, 1280, 768 or 390. Lowest contrast 6.2.
- Forced replies: `unsure`, limit, errors, `no_access`, `gone`, Helpdesk down. An illegal fix never reached page, state or storage.

**Fixed on the way:** pictures froze Approvals for 24+ seconds; now about 2 (T13). Made-up rows in empty lists got buttons (T15).

**Not run:** real AI (no key: "open the pay runs board" gives "no answer" with the Desk on and off), Safari, Firefox, touch, screen reader, server clone. Time recount: node test only. Wrong-frame message: node test only.

**Open**
- The row button sits half over the card's right edge: the only place that moves nothing.
- Below 1280 px, or with Guide off, the drawer covers row buttons; close it to pick another row.
- At 768 the time off list scrolls sideways to reach its button.
- "Stuck — needs setting up" on the Looking-at card stays English in Vietnamese (server text).
- P2 fix round 3 is not merged here; re-test after merging.

**Self-score: 9/10**
