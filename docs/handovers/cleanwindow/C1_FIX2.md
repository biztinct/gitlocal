# CLEANWIN C1 — fix round 2

Same rules as `C1_WINDOW.md`. A second check of 4a2486e2d confirmed the faults below by running the
real code. Several come from restoring a half-finished chat from page memory. **Replace that idea
with the simpler rule here; delete the "unfinished copy", row counting and mid-answer reload code.**

## The rule
1. **Closing the window never cancels what was asked or confirmed.** A question, its routing, a
   guide note, a report, a chart explanation, a plan's "Do it" and the browser steps of a pay run all
   go on to their end against the chat they began in, on calls that outlive the component (unbound
   services), and draw nothing. This covers:
   - a question closed during the routing check (today it is never sent);
   - **"Do it" pressed, window closed before the reply: when the reply carries `drive`, the run MUST
     be driven** (today the server marks it confirmed and nothing starts; pb_payai_actions
     `chat_patch.js` ~408 and ~654). Same for a send whose reply carries `drive`. Never drive twice.
2. **Page memory holds finished chats only.** If nothing was pending when the chat was put aside, "Go
   back" and Past chats may give the page copy back. Otherwise the chat is always read from the server.
3. **While an answer is still on its way in that chat**, the small link is replaced by plain text
   "PayAI is still answering in your last chat", and its Past chats row, if listed, is disabled with
   "Still answering". When it settles (answer or error) the link appears, pointing at that chat, and an
   open Past chats list is read again. A page reload simply shows what the server has.
4. **A pay run being driven is not "an answer on its way"**: its chat can be opened (from the server),
   and the person can type and ask there. Its card shows the running state; progress and the result go
   to the card on show found by `task_id`, never to an old object. Never a second "Do it".
   Sending, Clear chat and Past chats do not wait for pay-run promises.

## Also
5. To do and Guide show an old list after something was fixed on the same screen: refresh from the
   server when one of these panels opens (keep the old list on show meanwhile) (`coach.js` ~1353).
6. Clear chat that fails must give back the draft, if the box is still empty (`ai_insight_chat.js` ~1201).
7. Go back / opening a past chat wipes words typed while it loads (~2261): empty the box before the
   call, not after.
8. `coach.xml:63`: a comment still talks about the pill.

Node tests that drive the real components for each point (1: routing, report, Do it with `drive`, send
with `drive`, each closed before the reply; 3: settle with an answer and with an error; 4: type during
a run). Run every node suite and `gen_learn_data.py --check`. New words in English and Vietnamese at
the source. Report in 250 words or fewer.
