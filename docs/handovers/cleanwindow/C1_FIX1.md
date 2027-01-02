# CLEANWIN C1 — fix round 1

Same rules as `C1_WINDOW.md` (files only, no commit, no server, no "Odoo" in anything a person sees).
An independent check of commit a0b9dcd68 traced these. Fix all, each with a node test that fails
before the fix and passes after (drive the real component code, not a copy of it). Files: `coach.js`,
`ai_insight_chat.js`, and each add-on's `chat_patch.js`.

High
1. **Queue stuck after closing mid-report** (`coach.js` `_flush`, ~982-1004; reports `chat_patch.js`
   ~281). The report call is bound to the chat component, never settles once it is gone, and
   `_flushing` stays true: Questions, ⌘K, Explain and Desk cards do nothing until the page reloads.
   Tie the lock to the api it runs on; release it in `close()` and `_detach`; an older flush must not
   clear a newer lock. Closing during an ordinary answer must not make new presses wait for it.
2. **"Go back" loses the answer or opens the wrong chat** (`ai_insight_chat.js` ~2107-2152). Ask,
   close before the answer, reopen, go back: the page copy has no answer, and Past chats prefers that
   copy too; a plan card shows its old buttons; if the question is not saved yet the link opens an
   older chat. If the chat was busy when it was put aside, mark the page copy unfinished: the link
   still points at THAT chat; load it from the server and use the page copy only when the server has
   fewer turns. When the answer still on its way arrives and that chat is on show, load it again
   from the server, once. The call awaited must outlive the component.

Medium
3. **Closing during a pay run started from the chat locks that chat** (pb_payai_actions
   `chat_patch.js` ~713-754; `ai_insight_chat.js` ~2224). Use the unbound orm service for the run so
   its remaining steps finish, and clear `_driving`/`busy` on restored turns (a run still going must
   show its real state, never a second "Do it").
4. **Escape leaves the microphone on** (`coach.js` ~706). Close the panel when recording starts and
   when a lesson starts; the first Escape then stops the recording.
5. **No To do number on screens whose list is slow** (`coach.js` `_nowWanted` ~2284, 1374). Load it
   when the window opens, without holding up the opening; no number until it is known.
6. **Words typed straight after Clear chat are lost** (`ai_insight_chat.js` ~1181, 2485; reports
   ~132). Empty the box when Clear is pressed, not when the new chat arrives; while the chat is
   switching, Enter keeps the words in the box.

Low
7. Focus into a panel and back sometimes misses: try again after the redraw, as `_refocus` does.
8. `past.busy` stays true after closing mid-delete: reset it in `close()`.
9. A Questions press while an answer is awaited is dropped: disable the rows while busy.
10. The cursor after Clear chat depends on the reports add-on: set `_wantBoxFocus` first.
11. Remove leftovers: the `msg.live` branch, styles `lrn-gpulse`, `lrn-ctx`, `lrn-cline`, and comments
    about the opening card and the pill.

Run every node suite and `gen_learn_data.py --check`. Report in 250 words or fewer, one line per item.
