# CLEANWIN C2 — "Expand" opens the big PayAI window and the chat goes on there

Same rules as `C1_WINDOW.md` (files only: no commit, server, database, other agents; **never the word
"Odoo" in anything a person sees**; easy English, Vietnamese beside it; Payobook look).

## Why (owner, 2 Jan 2027, with a screenshot)
"Expand chart" opens a pop-up with the chart and the analysis, and no typing box. "I don't want to
collapse and go back to a smaller AI again … The collapse should go back, which is correct, but this
screen should also have the prompt field, to continue conversation in bigger window."

## What to build
The pop-up becomes a **big size of the same PayAI window**: one chat component, one stream, one typing
box. Do not build a second chat, and do not re-mount the chat when the size changes (no lost words,
answer, recording, scroll or focus).

1. `CoachHost` gets a size `state.big` (not saved; each opening starts at the normal size). Big =
   centred over a dimmed page, about `min(1320px, 94vw)` by 92vh, above the page as the pop-up is now,
   with focus kept inside; header, icon row, panels, Desk bar and typing box as in the small window. On
   a phone it fills the screen. Use CSS on `.lrn-drawer` (custom properties for `min()`: read the note
   at the top of `.lrn-drawer` in coach.scss). Docked: big covers the page; Collapse goes back to
   docked. The dock listeners must not shift the page while big.
2. Header: a button **Collapse** (Lucide minimize-2) while big; **Expand** (maximize-2) at normal
   size, so any chat can be made big. Words en/vi, tooltip, at least 36 px. Not on phones at normal
   width, where the window already fills the screen.
3. "Expand chart" under a chart makes the window big and brings that chart to the top of the view.
   While big, **every** chart in the chat is drawn in its large form: the chart-type buttons, the wide
   scrolling plot with readable names (`plotWidth`, `.payai-detail-plot`), "Click a bar to see more",
   and **Pin to dashboard** with its states. Its button then reads "Collapse" and returns to the normal
   size with that same chart in view. The chosen chart type stays after Collapse. The words, insights,
   Explain this chart and follow-up questions under the chart are the ones already in the chat: never
   shown twice. Text keeps a readable line length (about 90 characters); charts use the full width.
4. Asking in the big window: the question and answer appear below in the same stream; a new chart
   arrives large. Suggested follow-ups, icons, microphone, Past chats and Clear chat all work.
   Clear chat and opening a past chat keep the size.
5. Escape: menu, then recording, then panel, then big → normal size, then what it does today. A press
   on the dimmed page also collapses. Close closes the window. A lesson that starts, a screen that is
   opened from the chat, "See the people" and the report page return the window to normal size first,
   so that they can be seen. The report page opened from the big window must come out on top.
6. Remove `ChartDetail` and its dialog if nothing else uses them. The full-page chat keeps a working
   Expand: there the chart card itself grows to its large form in place (the page already has a typing
   box). The dashboard is not touched.
7. Charts must be redrawn to the new size once, without flicker, and old chart instances destroyed.

## Checks
Node tests on the real components: size changes do not re-mount the chat or lose typed words; Expand
brings that chart into view; the chart type and pin state survive; Escape order; a question asked while
big goes through the same route; a screen opened from the chat collapses first; guide-only people have
Expand and Collapse too. All node suites, `gen_learn_data.py --check`, and every PO entry must carry
`#. module:`, the `#. odoo-javascript` line for JS and a `#:` place (two entries without them broke
the upgrade last round; check each changed PO file with a script).
Report in 250 words or fewer, naming each older test you changed and why.

## First: five faults left from the third check (each with a node test that fails before)
A. `desk_chat.js:29`: a closed chat keeps `isLoading`, so the Desk waits 135 s.
   `chatBusy = () => !this._discarded && Boolean(this.state?.isLoading)`.
B. `coach.js:1273`, people without the PayAI role: closing while an answer is awaited loses the whole
   chat (there is no server copy), and "Go back" may open an older one. Always put the turns aside on
   close, and let the late answer finish into that saved list.
C. pb_payai_actions `chat_patch.js` `payaiDo`, `payaiTypedDo`, `payaiUndo`: return before setting
   `busy` when `switchingChat`, or a failed Clear leaves the card and the header locked.
D. `payaiUndoExpired`: change the card on show (`this.payaiShownCard(msg.card)`), not `msg.card`.
E. `_runAnswer`, `lastPageChat = work.id`: only if no later chat was put aside since.
