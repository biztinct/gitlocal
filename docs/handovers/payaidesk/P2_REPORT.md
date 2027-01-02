# PAYAI DESK P2, round 2: report

**A to E done.** Closed this session: C2 (rule below), C8 (single names, long numbers), missing tests.

**Which AI connection.** The company's own insights row alone decides on/off, models, limit and AI (on, with a key).
No own row: the row PayAI chat uses, with its Desk settings. A document-reading row never counts. Neither: no AI, the
checks still answer. The count is per person.

**Files.** New: `pb_payai_desk/**`, `test_payai_desk_settings.py`. Changed in `pb_payroll_ai_insights`: providers,
`payroll_ai_config.py` (4 stored fields: upgrade every database), `provider_settings.*`, `vi_VN.po`, `tests/__init__.py`.
Ledger T4, T10.

**Run.** Desk + settings, final code, fresh copy: 90 of 90 pass. Before the connection rule changed:
- Insights + `pb_payai_actions`: 52 of 444 fail, the same 52 on base.
- Existing data, 191 answers: no support note in a `setup` answer.
- Six questions at once, limit 1: one AI call.
- `payaidesk-p4` Helpdesk code gets the owner's note; others get `{}`.
- Chrome, 1440 and 500 px: saved without a key, reopened.

**Not run.** Real AI, server, Vietnamese on screen, the new help line in Chrome, a full ticket.

**Open.** Names the case does not know, or name parts that are findings words ("manager"), can reach the AI.
`rpc_case` repeats earlier `answer` lines; such a fact may also be in the note.

## Rpc contract (`payai.desk`, office staff only)
```
rpc_status() -> {enabled, ai, used, limit, subjects:[model]}          limit 0 = none
rpc_spot(res_model, ids) -> {id: note}                                first 80 ids
rpc_look(res_model, res_id)
  -> {ok:true, case_id, subject:{model,id,title,facts_line}, questions:[<=3], used, limit}
  -> {ok:false, state:'no_access'|'unknown'|'gone', text}             Desk off = 'unknown'
rpc_ask(case_id, question)
  every state: {case_id, state, headline, checks:[label], used, limit, limit_hit}
  answer            + facts:[{label,value}]
  setup, unsure     no more keys
  other             headline '' (Desk off: a sentence)
  no_access, gone   headline = the refusal, checks []; case_id 0 when it is not your case
rpc_step(case_id, kind:'solved'|'unsolved'|'ticket', text='') -> {ok}   ticket: text = its number
rpc_case(case_id) -> {ok:false, text}
  -> {ok:true, case_id, state, subject:{model,id,title}, question, headline,
      lines:[{question,state,headline,at}], tried:[{kind,text,at}], ticket_ref, created, updated}
  state: looking answered setup other unsure solved unsolved ticket
```
Server only: `_support_note(case_id, uid)` -> `{reason, facts, fix_steps, where}` or `{}`.

## Every sudo() (no with_user)
- `payai_desk_case.py` `_own`: a person's own case row
- `payai_desk.py` `rpc_look`: create that row
- `payroll_ai_config.py` `_desk_row`: AI settings; its fallback `get_active_config` already used sudo

Also read `_run` (SQL, own count) and `_open_request` / `_visible` (inbox rows with wider rights; only pointers taken).
