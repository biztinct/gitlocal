# P3 check 3 (6c78f1fa3)

Chrome on `pdesk_p3c3`; stand-in AI always gives set-up steps and matches only "stuck" questions.

1. **LEAK: a chat answer already on its way lands under the open record.** `desk_chat.js:66,152`. Asked PayAI, then pressed a row button: "Open Settings, then Approval Matrix…" appeared directly under "Looking at", like the Desk's own answer. The window is the whole AI wait (6 s here; timeout 120 s), so it is realistic. Until it lands, the ready question does nothing when pressed (`:79`).
   *Done:* with a case open, the late answer is not drawn under it; ready questions work or look disabled.
2. **WRONG: loose matches show pay-run lessons on leave and overtime.** `desk_guard.js:24-29,84`.
   - "How do I fix this?" (EN, VI) on a leave: steps to correct a payslip.
   - "How do I reject this leave?": "The pay run is thown away… every payslip in it is cancelled."
   - "How do I approve this leave request?": payslip steps and "Your role cannot do this here."

   Misleading, not harmless.
   *Done:* `fixerror` off the list; pay-run approve/reject lessons never shown for these records; quiet card instead.
3. **MINOR:** the quiet card says PayAI "can only answer questions about" this record, even when the question was about it ("What happens if I reject this?"). `desk_words.js`, `onlyThis`.
4. **MINOR, code only:** buttons on an older PayAI card still call ordinary chat (`desk_chat.js:66`).

**Sound**
- 26 typed questions (EN, VI, pay figures), spoken words, row switch, Desk off/on: no set-up steps. Only `rpc_ask`, `probe`, `answer_for`, `rpc_step` called, plus one content-free `rpc_note_turn` after a real Desk answer.
- Reload brings back only chat from before the case.
- Listed lessons, read in English after filtering, Vietnamese by word search: no settings steps.
- Close: words back, unsent; the next send uses ordinary chat. Desk off: ordinary.
- `ticket_ref`: own tickets only. Second user gets "", other company refused, portal blocked. No other server behaviour change.
- PayAI button: no overlap, Approvals and time off list, 1440 and 390.
- "First time on Inbox?" covers one row button until closed: acceptable.
- Strings fine; never two solid buttons seen.

**Tests:** node 137/137, server 88/88, settings 14/14.

**Not run:** real AI, microphone, drawer without PayAI chat, server clone.

**Verdict: FIX FIRST (1, 2).**
