# CHANGE D7 — no fix on screen; the solution rides hidden in the ticket (binding; overrides P2/P3/P4 where they differ)

Owner decisions D7, D8, D9 in `PAYAIDESK_PROGRAM.md`. Example the owner approved for the screen:
"This went to HR because the manager cannot approve yet. This needs a set-up change. Shall I raise a ticket?"

## The rule
Every verdict is one of two kinds:
- **info** — a safe answer (where the request is, who it waits for, who approved it and when, what a status means,
  why THIS user cannot press Approve when the reason is simply "it is waiting for somebody else"). Shown in full.
- **setup** — the cause can only be removed by changing a setting, a record's set-up (manager, login, approver) or
  an approval path, or by an administrator action (try again, move it, use the published path). The user gets:
  one soft reason sentence (`reason_user`), the line "This needs a set-up change.", and the ticket offer. Nothing
  else: no fix steps, no facts list, no names of settings screens, no doors, no "check again", no forward.
When in doubt a verdict is **setup**.

## Server (P2 change, module pb_payai_desk)
1. Each verdict carries `kind` and, for setup, a hand-written `reason_user` (EN + VI): true, soft, one sentence,
   naming no setting, no field and no fix. The full reason, the facts, the fix steps and where to change it form
   the **support note**.
2. `rpc_ask` return for a setup verdict: `{case_id, state:'setup', headline: reason_user, checks:[…], used, limit,
   limit_hit}` — and NOTHING from the support note. For an info verdict: `state:'answer'` with `headline`, `facts`
   (info facts only). `fix_steps`, `doors`, `forward`, `findings`, `note` leave the contract. No match →
   `state:'other'` (the client hands the question to normal PayAI, see P3) — `unsure` is used only when AI was
   asked, could not match, and the question is clearly about this record.
3. The support note is stored on the case (new field `support_json`) and is NEVER returned by any rpc on
   `payai.desk` (`rpc_ask`, `rpc_case`, `rpc_look`, `rpc_step`), not even to system administrators. `rpc_case`
   returns only what the user saw: question, headline, the tried list, the conversation lines.
4. The AI model: for a setup pick the model's `reply` is DISCARDED (the deterministic `reason_user` is shown), so
   the model can never word a fix to the user. For an info pick the reply is allowed as before, with one more
   validation: drop it when it contains any fix-step text or door label of any finding. The prompt tells the
   model never to say how to fix anything.
5. Remove `rpc_forward`, `rpc_recheck`, the door/allowed code and the administrator-lookup code (and their
   `sudo`/`with_user` uses). Keep `rpc_step` for `solved` (info answers: "Did this answer it?"), `unsolved`,
   `ticket`.
6. New method for the ticket: `payai.desk._support_note(case_id, uid)` (not an rpc; name must start with `_`) →
   returns the support note dict `{reason, facts:[{label,value}], fix_steps:[…], where:[labels]}` only when the
   case belongs to `uid`; otherwise `{}`. The Helpdesk calls it on the server (below).
7. Tests: no rpc return for a setup verdict contains any fix step, fact value, door label or screen name (assert
   by scanning the JSON for every string of the support note); an info verdict still answers; a user cannot fetch
   another user's support note; the model's reply for a setup pick is ignored even when it contains a fix.

## Screen (P3 — replaces items 7–9 and the "Differences" list of P3_HANDOVER.md)
- After the checks tick: 
  - `answer` (info): the headline, a "What I found" fold with the info facts, then "Did this answer it?" —
    "Yes" (quiet thanks, case ends) / "No" (ticket offer).
  - `setup`: the reason sentence; a second line "This needs a set-up change by the support team."; ONE primary
    button **Raise a ticket**; a quiet "Not now". No fold, no other button.
  - `other`: the Desk says nothing itself; the question goes to normal PayAI (the usual route) with the record's
    title kept as context text, and the usual answer appears. Under it a quiet line "Still stuck? Raise a ticket".
  - `unsure`, `limit_hit`, AI off, error: as in P3_HANDOVER, with "Raise a ticket" as the way on.
- Removed from P3: doors, "Take me there", spotlight, the third picture, "Check again", "Send this to an
  administrator", the lock line. Pictures: the row and the screen only.
- Wording on every card must never promise that PayAI found a fix ("I have noted what I found for the support
  team." is fine).

## Ticket (P4 change, module pb_helpdesk + the glue)
- The pre-filled Add Ticket shows the user ONLY what they already saw: their question, the reason sentence, the
  conversation, the pictures. The block title stays "What PayAI Desk found". No "Already tried" list unless the
  user did something. No fix anywhere in the browser of the person raising the ticket.
- The prefill carries `payai.case_id`. On the SERVER, when the ticket is created, the support note is attached:
  `pb.desk` gets a small extension point (a method that returns `{}` by default); `pb_payai_desk` (which now
  depends on `pb_helpdesk`) overrides it and returns `payai.desk._support_note(case_id, uid)`. It is stored with
  the ticket under a separate key (`payai_support`), cleaned with the same `plain()` rules and size caps.
- **Visibility (D8)**: `payai_support` is sent to the browser ONLY in the Payobook support inbox view (the support
  team role on the main site). Every other read path — the requester's own ticket, the client's HR lead and
  Administrator roles, lists, exports, notifications, e-mails — must not contain it. Enforce on the server where
  the ticket payload is built; hiding it in the browser is not enough. If tickets travel from a client database
  to the main site, the note must travel with the ticket and must not be stored readable to client roles on the
  way.
- Support view: a card **PayAI's suggested fix** (reason, facts, numbered fix steps, where to change it) with a
  small note "Only the support team sees this."
- Tests: the requester's and each client role's ticket payload never contains any string of the support note;
  the support view does; a forged `case_id` of another user attaches nothing.
