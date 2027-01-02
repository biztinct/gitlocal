# P5 report (before release)

Uncommitted. No version bumps.

**Lessons (EN+VI, `author/data.js`, regenerated):** `askdesk`, `sendticket` (both on the Desk's allow-list), `desksettings` (administrators; left off it). `askdesk` says support makes set-up changes and gives no fix. Updated: dashboard "How to get help", Settings, Inbox suggestions. `HELP_DESK.md` describes the new form.

**Field help (Inbox, Fields list):** `desk_switch`, `desk_row`, `desk_looking`, `desk_ticket`. List only (D3), so `test_plainwords_p1b` now exempts these four. Helpdesk and AI settings have no field help; the lessons cover them.

**Code:** three "Show me" anchors, `guide_truth.py`, `launcher.js` (menu words translatable), darker text on green lesson boxes (`coach.scss`).

**VI:** new `pb_helpdesk` file; 48 AI settings strings; one in `pb_settings`; "luồng duyệt" and "Yêu cầu hỗ trợ" made consistent; "Hồ sơ"; clipped phone placeholder shortened.

**Tests**
- Desk node 143/143. `pb_learn` node: 1 old failure. Generator check passes.
- Server: 589 run, 18 failed, all in `pb_learn`; Desk, settings and Helpdesk clean. One was mine, fixed and re-run. The other 17 name nothing I added; base not re-run.
- `check_contract.py`: 4 failures, the same 4 at base.

**Chrome** (local copy, stand-in AI). Full story to ticket: EN 1440, VI 390. Lessons and settings: not every width in both languages.
- Late fix (i): the answer landed above Looking at.
- Late fix (ii): both questions gave the quiet card, on a request and a leave.
- Ticket #80: support saw the amber card with reason, fix and place; the requester's ticket view did not. The inbox opened only because my scratch launcher treated the copy as the main site.

**Open**
1. With AI on, the ready-made "Why is this stuck?" still asks the AI and uses a question. When the stand-in said "none", the person got "I have no answer". Suggest matching ready-made questions first (`answer.without_ai`).
2. Time off's own approval queue has no Desk button; Inbox and plain leave lists do.
3. Switching on before the list loads shows "Nothing to ask about on this screen".
4. Older Approvals strings lack VI (about 150 in the export).

**Not run:** real AI, `pb_approval_config` tests, server clone. Copy, screenshots and scratch deleted.
