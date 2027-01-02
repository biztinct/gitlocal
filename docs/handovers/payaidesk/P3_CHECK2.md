# P3 check 2 (54ce9003b)

Chrome 1440/768, scripted stand-in AI, about 30 questions with a case open.

1. **LEAK: refused answers return after a reload.** `desk_chat.js:132` only skips drawing; the server saved the reply and `_loadHistory` (`ai_insight_chat.js:1907`) draws it. Seen with a case open: "Open the person's profile, press Edit, and type the name of the boss in the Reports to box."
   *Done:* history never returns a refused reply, Desk on or off.
2. **LEAK: set-up steps inside a figures answer.** `desk_guard.js:188-193`. Shown: "Open their profile, go to the Work tab and enter a name in Reports to." 7 of 8 such sentences passed the word check.
   *Done:* with a case open, figures answers carry no instructions.
3. **WRONG: false "This needs a set-up change by the support team."** `desk_guard.js:191`. Replaced the honest "your role is not allowed to read the wages"; also shown for "can I add a note for the approver".
   *Done:* access refusals are shown; other word matches say "I am not sure".
4. **WRONG: everyday how-to refused.** Apply for leave (EN, VI), cancel leave, send back: always "I am not sure". No listed lesson covers them.
   *Done:* checked lessons for these.
5. **WRONG: PayAI's button still covers row buttons.** `desk.scss:150`. Approvals, 1440: about two thirds of one hidden.
   *Done:* no overlap.
6. **LEAK, small:** Inbox Screen guide › field help › Common mistake: "Someone who sets up approvals must name the missing person… press Try again" (`pb_approval_config/learn_manifest.py:170`).
   *Done:* hidden with a case open.
7. **MINOR:** allowed tour `sc_welcome` (`desk_guard.js:29`) opens Settings › Formula Engine. *Done:* off the list.
8. **MINOR:** "Ticket #1 raised" is per browser; no fallback to the server's number. *Done:* `rpc_look` returns it.

**Acceptable:** "Open the lesson" (Inbox lesson only names the Approval Matrix); older PayAI card buttons (code only). Other listed lessons are clean once filtered.

**Sound:** direct set-up questions all refused, typos and Vietnamese included. Desk off: four questions answered in full; without a case every patch falls through (code). Time off buttons clear at 1440 docked; at 768 the open drawer covers them. 180 rows, 179 dots. One solid button; Escape focus; no `:has()`; row dropped (code); D7 not weakened; strings fine.

**Tests:** node 139/139. Server 87/87 in `pb_payai_desk`; the other 14 of "101" sit in `pb_payroll_ai_insights`, not run.

**Not run:** real AI, drawer without PayAI, heap, server clone.

**Verdict: FIX FIRST (1, 2, 3, 4, 5).**
