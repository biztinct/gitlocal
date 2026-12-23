# PAYAI DESK P2 — independent check

No leak of a closed record found. Paths are under `pb_payai_desk/` unless named.

## Must fix
1. **WRONG: blames the wrong person.** `desk/checks_approvals.py:226-230`. For leave the login comes from `leave_manager_id`, but the name comes from `parent_id`. Test: manager Bea (login on), leave approver Nia (login off). Answer: "The login of the manager, Bea, is switched off", and the door points at `parent_id`. Other reasons share the code (read, not tested).
   *Done:* name, facts, fix and door follow the person actually asked.
2. **WRONG: the off switch can be ignored.** `pb_payroll_ai_insights/models/payroll_ai_config.py:149`. With this company's row saved as off, limit 5, `_desk_settings()` returned on, limit 100, once another company's connection, or an active OCR one, existed. With no saved key, saving fails ("Add the API key first."), and with no row the Desk is on.
   *Done:* this company's insights row decides on/off and limit; both can be saved without a key.

## Should fix
3. **WRONG: the AI can invent a reason.** `desk/answer.py:196-223` meets the brief (names, numbers) but lower-case words pass. A fake model's "no, [person-1] refused because the request is fake." became the headline with the real name restored. It is stored for the ticket too.
   *Done:* unsupported words drop the reply, or the checked reason is the headline.
4. **MINOR: monthly limit is soft.** `models/payai_desk.py:273-280`. Limit 1, six parallel `rpc_ask` on six cases: six AI calls.
   *Done:* reserve the call under a per-user lock first.
5. **MINOR: `rpc_case` after access is removed** (`:216`) still returns the saved reason and facts; look, ask, recheck and forward refuse. (Text already shown.)
   *Done:* re-open the record first.
6. **MINOR: repeat notices.** `rpc_ask` erases `_sent_to` (`:159`): five ask + forward rounds sent five notices.
7. **MINOR: wrong refusals.** A time-off officer who can read a leave is told "You cannot open this record". With the request's company unticked, long waits are missed and the note says the same.
8. **MINOR: question text.** Lower-case first names and bare amounts ("marta", "15000000") reach the AI. Existing PayAI does this too.

## Checked, sound
- Desk and inbox agreed on access for nine test users; queue entitlement is checked first.
- Other people's cases refused; administrators read all, across companies (brief).
- Forward's yes/no gate as the administrator is sound (read).
- Sudo, wrong user, portal and unknown models refused. Doors are server-built; none reaches Settings › Access.
- Findings go out with names as marks, no typed text. Invented picks and markup dropped; one step-up. AI needs `group_payai_user`, as PayAI chat does.
- A placeholder key survived the upgrade; no path wipes or returns it.
- No visible "Odoo", emoji, customer names, version bumps or forbidden edits. Vietnamese present; no `.pot` exists.

## Tests
- Desk + settings: 73 of 73 pass (checks 1–10; settings on the server side only).
- Insights + PayAI actions: the same 52 fail on base and with the change.
- Not run: real AI, e-mail, browser, server.

**Verdict: FIX FIRST (1, 2).**
