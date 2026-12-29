# R5 round 1 — from the independent check of the live report page

Scope: `pb_payai_reports/static/src/**`, `pb_payai_reports/tests/` (static and .mjs tests) and the
manifest. Nothing else. No commit. **"Odoo" never in a visible string.**
Allowed now: add `'pb_payai_desk'` to the manifest `depends` so this module's assets always load
after the Desk's (the Desk is installed on every site). Read
`pb_payai_desk/static/src/js/desk_chat.js` before you start.

1. BLOCKER — reports crash in the helper drawer. `chat_patch.js` ~183 adds `ReportPage` to
   `AiInsightChat` and `AiInsightChatFull` only; `desk_chat.js:22` gives `AiInsightChatEmbedded`
   its own copied `components`, so the drawer throws "Cannot find the definition of component".
   Done when: `ReportPage` is registered on `AiInsightChatEmbedded` too, whichever file loads
   first, and a test loads the desk patch before AND after this patch and checks the component
   is found.

2. SERIOUS — reports take over an open Desk case. The wrap at `chat_patch.js` ~197 sits outside
   the Desk's `_routeAndDispatch` (`desk_chat.js:60`); the Desk's rule is that everything typed
   goes to the Desk while a case is open.
   Done when: with a Desk case open there is NO `rpc_is_report` and NO `rpc_ask` call and the
   Desk gets the text (test); if a case opens while a report page is showing, the page closes
   to its chat bubble ("Open" still works later) and the "Changing this report" chip goes; the
   Desk's message filter never replaces a report bubble.

3. Side-by-side view: opening the report must not move focus to the Close button
   (`report_page.js` ~66, `dialog.show()` focuses the first focusable element). Done when the
   cursor stays in the chat box in the side-by-side view; the phone sheet and drawer sheet may
   take focus (put it on the title, not on Close) and Escape closes them.

4. "What is behind this": the server now sends ready text. From this round `rpc_behind` rows
   carry `value` as an already formatted string and no `decimals` key (the orchestrator changes
   the server). Done when: the drawer renders every key that comes, in order, with the column
   titles in `about.columns` (a list of `[key, title]` pairs, already translated) when present,
   and has no hard-coded "Decimal places"/"Currency" column titles of its own.

5. A message can be lost while `rpc_is_report` runs (`chat_patch.js` ~23, ~77, ~102): the box is
   cleared first; if the drawer or page closes before the answer, nothing is sent and no bubble
   shows. Done when: the person's own bubble shows at once; closing during the check still
   sends the message to the ordinary chat exactly once (test).

6. Contrast: the date in "My reports" (`report_page.scss` ~148) uses `--pc-muted`, really
   `#6B7280`, 4.08:1 on the hover colour `#EDEAF8`. Done when at least 4.5:1 at rest, on hover
   and on focus, computed with the real token values (name them in a comment).

7. Keyboard: one Tab stop per source in a chart or table (not one per bar or point); the mouse
   still works on every mark; give that stop a spoken name ("See what is behind this chart").

Report: per item what changed (file:line), tests run and their counts.
