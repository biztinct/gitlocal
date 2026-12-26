# PAYAI DESK P2, round 2: independent check

Paths are under `pb_payai_desk/` unless named. Tested over real HTTP on a local copy, since dropped.

## Findings
1. **WRONG (must fix): the ticked company decides, not the record's.** `models/payai_desk.py:73`, `pb_payroll_ai_insights/models/payroll_ai_config.py:141`.
   Test: Alpha had the Desk off, limit 1. A user of Alpha and Other ticked Other (on, limit 0). `rpc_look('biz.approval.request', <Alpha's id>)`, then `rpc_ask`, answered. Alpha's facts went to Other's AI connection, names redacted. This also escapes Alpha's limit. The rule does not say which company; this is my reading.
   *Done:* look, ask and AI use the record's company; a two-company test.
2. **LEAK (accept or redesign): a system administrator can get the note with server-side code.** `models/payai_desk_case.py:54`. Both returned it:
   - `mail.template.create`, subject `{{ object.env['payai.desk.case'].sudo().browse(ID).support_json }}`, then `mail.compose.message` create and read.
   - `ir.actions.server.create` on `res.partner`, code calling `_support_note`, then `run`.

   Officer and ordinary user: refused. This group can read any stored value this way. Client administrators normally lose the group at set-up, except protected logins.
   *Done:* the owner accepts it, or the note is not readable in the client database.
3. **WRONG: a switched-off approver gets a safe answer.** `desk/checks_approvals.py:362,624,643`. Bob's login was switched off while he held the step. Answer: "Bob Approver has not decided yet. It has waited 14 weekdays." The note never mentions the login (ledger T12).
   *Done:* an inactive approver gives a `setup` verdict with a note.
4. **MINOR: one question can cost several AI calls.** Four simultaneous asks on one case made 10 counted calls: the case write collides and the rpc reruns.
   *Done:* a retry does not call the AI again.
5. **MINOR: a failed hard model loses the first result.** `models/payai_desk.py:256-259`. Everyday unsure, hard model error: "hm?" got the only problem's answer.
   *Done:* it returns `unsure`.

## Sound
- **Note:** 40 calls each as asker, officer, administrator and portal. Reads, export, grouping, search and sort on `support_json` refused; underscore methods blocked. Only administrators read others' cases (brief). None seen in INFO logs.
- **`rpc_case`** repeats only headlines already shown: acceptable.
- **`reason_user`:** all read, EN and VI; none names a setting, field, screen or fix.
- **S1–S4, S8:** outsiders, foreign cases, foreign companies and portal refused; dots empty.
- **Round 1:** 1, 5, 7, 8 fixed (code, module tests). 2 fixed within one company. 4: 12 parallel asks, limit 3, 3 calls. SQL is parameterised; failed calls are refunded, which is sensible.
- **AI:** ten hostile replies: nothing reached the screen or case. One step-up.
- **Helpdesk:** no browser path found to `_support_note` under sudo; `payaidesk-p4` passes its own uid.
- **Removed code** is gone. Sudo: `_own`, case create, `_desk_row`. SQL: `_used`, `_reserve`, `_give_back`. All bookkeeping.
- **Rules:** no breach found.

## Tests
Desk + settings: 90 of 90 pass. Not verified: neighbouring suites against base, real AI, month boundary, missing usage table, screens.

**Verdict: FIX FIRST (1). The owner should accept or reject 2; fix 3 before clients use it.**
