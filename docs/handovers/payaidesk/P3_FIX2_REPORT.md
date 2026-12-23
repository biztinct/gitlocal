# P3 fix round 2 — report (uncommitted)

**A. Done.** With a case open, questions go only to the Desk. `other` gives a checked lesson (`learn.intent.probe`, exact or contained match, no AI) or the quiet card. Neither is saved to chat. AI word checks removed.
**B.** `sc_welcome` off; also `firstday` (sends people to that tour), `whatnext` and `whatpage` (built live). **No lesson exists** for apply for leave, cancel leave, or a note for the approver. Send back has only `rejectright` (writing the note) and `sentbackvsturneddown`.
**C.** PayAI's button is round while the Desk is on and leaves the row buttons' column.
**D.** `rpc_look` gained `ticket_ref`: the caller's own latest ticket on that record. Browser memory removed.

**Changed:** `pb_payai_desk` only; no stored field. Ledger T19, T20.

**Tests:** Desk node 137/137. Server 102/102 (Desk 88, settings 14). pb_learn node: only `lesson_panel` red (known).

**Chrome 1440, stand-in AI that always gives set-up steps:** set-up and pay-figure questions got the quiet card, "How do I approve overtime?" a lesson. No chat calls; history unchanged after reload. Close put the words back, unsent. "Ticket #1 raised" survived clearing the browser. No overlap on Approvals, 390–1440. No console errors.

**Known**
- "How do I approve overtime?" shows the pay-run lesson (T20); approve/reject lessons mean pay runs.
- An answer already coming when a record is opened still appears.
- The "First time on Inbox?" pop-up can cover row buttons.

**Not run:** real AI, voice, no-chat drawer in Chrome, Time off rows, server clone.
