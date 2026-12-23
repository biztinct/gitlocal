# PAYAI DESK P3 — the Desk on screen (build brief)

Read first: `PAYAIDESK_PROGRAM.md` (D1–D9), `CHANGE_D7.md` (binding), `PAYAIDESK_LEDGER.md` (rules R1–R10, facts,
traps), `FACTS_SCREEN_AND_TICKET.md` (F19–F27), `P2_REPORT.md` (the EXACT rpc contract you call — it wins over
`P2_HANDOVER.md`), `P4_REPORT.md` (the Helpdesk pre-fill hook). Then play **Part 2** of `docs/design/payai-desk-poc.html`: it is the visual and
behavioural spec, with the differences listed under "Differences from the mock-up" below.

## Goal
With the **PayAI Desk** switch on, record rows carry a small round Desk button. Pressing it opens PayAI on that
record: a picture, up to three ready questions, the user's own question, the checks, then either a safe answer on
screen, or — when the cause needs a set-up change — ONE soft sentence of reason and a ticket (owner rule D7: the
user is never shown a fix and never sent to a settings screen). Off = the product exactly as today.

## Design
Client code in `pb_payai_desk/static/src/` (add `pb_learn`, `pb_hub` to its depends; bundle `web.assets_backend`).

1. **Service `payai_desk`**: holds `{on, status, case, pictures[]}`. On start calls `rpc_status`; when not
   `enabled` or the user is not internal, nothing is added anywhere. `on` is remembered per user in localStorage
   (key includes the uid). Exposes `look(model, id, rowEl)`, `ask(text)`, `step()`,
   `openTicket()` (design item 8), `end()`.
2. **Switch**: a systray item next to Helpdesk (F19): a pill "PayAI Desk" with a switch (`role="switch"`,
   `aria-checked`), Lucide-style icon from the existing sprite, title "Ask why about a record". Phone width: icon
   only. First time it is turned on: a one-line coach bubble "Press the round button on a row to ask why."
3. **Row buttons**: one delegated scanner (MutationObserver on the action area, debounced) gives every element
   with `data-desk-model` + `data-desk-id` whose model is in `status.subjects` a round Desk button (32px, dark
   indigo, label "Ask PayAI Desk" on hover/focus, `aria-label` "Ask PayAI Desk about this row"), placed inside the
   row's action area without covering existing buttons and without changing row height. Desk off → buttons and
   dots are removed from the DOM.
   - Add the two attributes to the approvals inbox row (`div.pbam-req`, F22: model `biz.approval.request`, id =
     the card id; skip `pb_lifecycle` task cards). This is the ONLY edit allowed in `pb_approval_config`.
   - Standard list views: patch the list row (F23) to set the attributes when `resModel` is a subject.
   - An open form of a subject model: the drawer's opening state offers "Ask about this record" (F21).
4. **Dots**: for visible rows call `rpc_spot` (≤80 ids, debounced, once per render); rows returned get a small
   amber dot with the note as its title/`aria-label`. Never block rendering on it; fail silently.
5. **Press** → take two pictures first (the row, then the visible screen) with html2canvas-pro (F26: load the
   library by URL, no global clash; exclude the PayAI drawer and the Desk buttons from pictures; JPEG, longest
   side ≤1600px, ≤350 KB each; keep as Blobs in the service; a failed picture is skipped, never an error) →
   `rpc_look` → open the drawer with a **Looking at** card via `openHelper({card})` (R8/C10): thumbnail, title,
   facts line, question buttons, "Or type your own question below". States: `no_access` ("You are not allowed to
   see this record."), `gone`, `unknown` — each with one plain line and a way on.
6. **One place to type**: while a case is open, a chip above the typing box reads "Asking about: <title>" with a
   close ✕; text sent while the chip is there goes to `rpc_ask`, not the normal route. ✕ or `end()` returns the
   box to normal. Under the box a quiet line "<used> of <limit> Desk questions used this month" (hidden when the
   limit is 0).
7. **Asking**: the user's bubble, then a checks card: a spinner line "Reading this record…" until the answer
   arrives, then the returned `checks` labels tick one by one (≤1.2 s in total), then ONE card by `state`
   (CHANGE_D7 "Screen" section is binding; contract in P2_REPORT.md):
   - `answer` (a safe answer): the `headline`; a fold "What I found (n)" with `facts`; then a quiet row
     "Did this answer it?" — outline "Yes" (→ `rpc_step(case,'solved')`, a small green "Glad that helped." line,
     case ends) and outline "No" (→ `rpc_step(case,'unsolved')`, then the ticket offer card below). No solid
     primary on this card.
   - `setup` (needs a set-up change): the `headline` (one soft reason sentence from the server, shown as is);
     second line "This needs a set-up change by the support team."; ONE solid primary **Raise a ticket**; a quiet
     text button "Not now". Nothing else: no fold, no facts, no steps, no link to any screen.
   - `other`: the Desk draws nothing of its own. The same text is sent through the NORMAL PayAI route (as if the
     chip were not there) so the usual how-to answer appears; under that answer a quiet line "Still stuck? Raise a
     ticket". The chip stays.
   - `unsure`: "I am not sure. I could not find a clear answer in the records I am allowed to read." + primary
     "Raise a ticket".
   - `no_access` / `gone`: the server's `headline`, and the case ends.
   - `limit_hit` true (with any state): add one quiet line "You have used this month's Desk questions. I answered
     from my ready-made checks."
   - network/server error: "That did not work. Try again." + Retry.
   Ticket offer card (after "No"): "Shall I raise a ticket? I will include your question and the pictures." +
   primary **Raise a ticket** + "Not now".
   Wording rule: never say or imply that PayAI knows the fix. Allowed: "I have noted what I found for the support
   team."
8. **Raise a ticket** → `payai_desk.openTicket()`: get `rpc_case(case_id)`; open Add Ticket through the Helpdesk's
   `openDesk(url, path, onUnavailable, prefill)` (it is in this folder now — read `pb_helpdesk/static/src/report.js`
   and the "For the Desk builder" notes in `P4_REPORT.md`) with prefill `{text: <the question>, payai:{case_id,
   record: <subject title>, found: <the headline the user saw>, tried: [], conversation: [{who,text} from
   rpc_case lines]}, pictures: [{blob,label,note} — "The record", "The whole screen"]}`. Listen for the
   `pb-desk-created` window message, accepting it only when `event.origin === window.location.origin` AND
   `event.source === <the frame>.contentWindow`; then `rpc_step(case_id,'ticket', reference)`, show
   "Ticket <reference> created. You will see the reply in Helpdesk." with an outline "Open Helpdesk" button, remove
   every "Raise a ticket" control of that case, and end the case. If the Helpdesk is unavailable: "The Helpdesk
   could not be opened. Try again." + Retry. Put `data-payai-desk` on Desk buttons and dots (keeps them out of
   pictures).
9. Starting a second case while one is open ends the first quietly. Closing the drawer keeps the case; the chip
   is still there when it reopens. Reloading the page ends the case (pictures are in memory only).
10. **Left over from P1 (do it here, you are in the coach files anyway)**: the Time screen's amber strip count is
    not read again when the user returns to Time with the drawer open (`pb_learn/static/src/coach/coach.js` ~2254,
    `rn.asked && !refresh`): after an entry is fixed the strip can show the old number until Screen guide is
    pressed. Done = the lazy count is asked again when the screen/tab is (re)entered while a Screen guide card is
    showing; still never with the drawer closed. Add a node test.

### Differences from the mock-up (binding)
- Owner rule D7–D9: NO fix on screen, no "Take me there", no lit-up box, no "Check again", no "Send this to an
  administrator", no doors, no third picture. `rpc_forward` / `rpc_recheck` do not exist.
- No PayAI button in the top bar (F19): only the switch is added there.
- PayAI never changes data.

## Files
In scope: `pb_payai_desk/static/**`, `pb_payai_desk/__manifest__.py` (assets, depends), small additive patches in
`pb_payai_actions`/`pb_payroll_ai_insights` chat files ONLY where a hook is required for item 6 (prefer patching
from `pb_payai_desk`), the two attributes in `pb_approval_config/static/src/xml/inbox.xml`, new card styles, VI
strings, tests. Must not touch: server code of P2 and `pb_helpdesk` except a bug you prove with a test (say so), vendored addons, `tools/`, `ops/`.

## Numbered checks
1. Desk off: no Desk button, dot, chip or request anywhere; the inbox DOM is unchanged apart from the two data
   attributes. Not enabled in settings or portal user: no switch.
2. Switch on → buttons on inbox rows and on a subject list view; state survives reload; off removes them.
3. Buttons never cover or shift existing row buttons at 1440, 1280 and 768 px.
4. Press → two pictures taken (drawer, Desk buttons and dots not in them), Looking-at card with ≤3 questions.
5. Each state renders as specified: `answer` (no solid primary), `setup` (exactly one: Raise a ticket), `other`
   (normal PayAI answer + quiet ticket line), `unsure`, `no_access`, `gone`, `limit_hit`, error + Retry.
6. D7 proof: for a `setup` answer, nothing in the DOM, in component state, in localStorage or in any rpc response
   seen by the browser contains a fix step, a settings-screen name or a link to a settings screen. A node test
   feeds a `setup` answer that ILLEGALLY carries extra keys (`fix_steps`, `facts`, `doors`) and asserts the card
   ignores them.
7. Raise a ticket opens Add Ticket pre-filled (question, the reason sentence, conversation, two pictures); after
   Create the case is `ticket` with the reference (`rpc_case`), the confirmation line shows, and no second ticket
   can be raised for that case. A `pb-desk-created` message from a wrong origin or another frame is ignored.
8. "Yes"/"No" on a safe answer are recorded (`rpc_case` shows them in order).
9. One place to type: chip routes text to the Desk; `other` falls through to normal PayAI; ✕ restores normal
   PayAI; normal PayAI flows (Screen guide, a how-to question, "open the pay runs board") still work with the Desk
   on and off (C3/C4).
10. Keyboard and screen-reader labels on switch, row buttons, folds, cards; focus visible; contrast ≥4.5:1.
11. Item 10 of the design (Time strip count re-read) with its node test.
12. Node tests for the card builders and the service's state machine; existing suites still pass (the known
    `lesson_panel` failure aside). No "Odoo", no emoji, VI twins for every string.
13. Walk it yourself in headless Chrome on a local copy as a back-office user (ledger R9), at 1440 and 768 px:
    switch on → inbox row → a question that gives `setup` → Raise a ticket → Create; and one `answer` case.
    Say exactly what you saw and what you could not walk. Delete screenshots.

Report: `docs/handovers/payaidesk/P3_REPORT.md` (R10).
