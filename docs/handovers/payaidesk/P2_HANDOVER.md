# PAYAI DESK P2 — the Desk server (build brief)

Read first: `PAYAIDESK_PROGRAM.md` (decisions D1–D6, white-label rule), `PAYAIDESK_LEDGER.md` (rules R1–R10; facts
F10–F18 — do not work them out again), then play **Part 2** of `docs/design/payai-desk-poc.html` to see what the
answers must feed. You build the server only. No screen work (P3), no ticket work (P4).
You work in `/Users/adity/Documents/GitHub/gitlocal-worktrees/payaidesk-p2` (branch `payai-desk-p2`) — wherever
the ledger says "payaidesk", use this folder instead. Another builder is in the sibling folder on `pb_learn`.

## Goal
A user points at ONE record and asks why. The server reads that record strictly as that user, runs ready-made
read-only checks, and returns a structured answer: what was read, the reason, the facts that prove it, the fix
steps, and the places the user may open. A small AI model only matches the question to a finding and words one
sentence. It works without AI too. Every AI question is counted against a monthly limit.

## Security rules (the orchestrator reads this part of your diff line by line)
- S1 Business data is read ONLY (a) through the ORM in the caller's own environment, after `has_access('read')` on
  the record and with normal field access, or (b) through a product facade that already applies the screen's own
  rules for that user (for approvals: `pb.approval.inbox.get_request`, F16). Never `sudo()`, never `with_user` to a
  stronger user, never raw SQL, for anything that ends up in an answer.
- S2 Approval steps, seats, decisions and events are readable by any staff login (F17). NEVER read them unless the
  request gate passed first for this user (get_request succeeded for a scope the user holds). Write a test that a
  user who cannot see the request gets `no_access` and zero facts, even when asking by a guessed id.
- S3 The registry wrapper that runs a check must refuse to run when `env.su` is true or `env.uid` is not the
  caller, and must catch `AccessError`/`MissingError` per check: that check then contributes nothing except the
  neutral note "part of the reason is in a record you cannot open". Never return raw error text (PA6/PA31/PA33).
- S4 The pointed model must be on the registry's list of subjects. Anything else → `unknown` (no reads at all).
- S5 A "place to go" is offered as allowed only when the server confirms THIS user may open it (left-menu
  visibility `pb.sidebar.item.visibility_for(user)` / `gate.screen_state`, and for a record `has_access('write')`).
  Never a door into Settings › Access (reuse `gate.access_request` / `scrub_card`).
- S6 Before any model call, people's names and other personal values are redacted the way PayAI already does it
  (PA9, `redaction_map`); the model's text is un-redacted on return. The model receives only findings this user
  was allowed to read.
- S7 `sudo()` is allowed only for bookkeeping: creating/updating the user's own case row, reading the AI config,
  counting the user's own usage, and finding which administrators could fix something (names only).
- S8 Back-office only: every rpc refuses users who are not internal (`base.group_user`).

## Design
New module **`pb_payai_desk`** (depends: `pb_payai_actions`, `pb_approval_config`; category/licence/author like
`pb_payai_actions`; not auto-installed). Layout: `models/`, `desk/registry.py`, `desk/checks_approvals.py`,
`desk/answer.py`, `security/`, `tests/`, `i18n/vi_VN.po`.

### 1. Registry (`desk/registry.py`)
- `@desk_subject(model, title=fn, facts_line=fn, resolve=fn|None)` registers a pointable model. `resolve` may map
  it to a canonical subject (e.g. `hr.leave` → its approval request, only after S1/S2 pass).
- `@desk_check(subject_model, key, label)`; a check is `fn(env, record, ctx) -> Finding | None` where Finding =
  `{key, label (what was read, e.g. "Read the approval path it used"), facts:[{label,value}], verdict:None |
  {code, severity:'problem'|'info', question (the plain question this answers), reason, fix_steps:[str],
  doors:[{key,label,hub:{…F13},record:(model,id)|None, spot:str|None, needs:'write'|'open'}],
  admin_group:xmlid|None}}`. All text through `_()` with VI in the `.po`.
- `@desk_spot(subject_model)` : cheap rule `fn(env, records) -> {id: short_note}` for the amber dots. No AI.

### 2. Approvals pack (`desk/checks_approvals.py`) — subjects `biz.approval.request` and `hr.leave`
Build every check on the output of `get_request` plus as-user ORM reads of the employee (use `hr.employee.public`
when the user cannot read `hr.employee`). Checks, each with a verdict when its condition holds:
- `state`: where the request is and who it waits for (info).
- `stuck`: state `blocked` → reason from `_blocked_message` / `block_reason`; fix: set the missing thing, then
  press "Try again now it is set up"; door: the employee record (spot the manager field).
- `manager_not_asked`: the route has no active/past manager seat although the path has a manager step (skipped /
  `include_reason` / HR step added, F11). Facts: manager on the record, whether that manager has a login, is
  active, is the requester. Reasons (pick the true one): no manager recorded; manager has no login; manager's
  login is switched off; manager is the person asking; path for this person's group has no manager step. Fix
  steps and the door follow the reason.
- `stand_in`: the seat is held by a stand-in (`resolved_via` / `acting_user_id`) → who and why.
- `older_path`: request `version_id` differs from the published version → "sent before the path was changed";
  fix: an approvals administrator can press "Use published v…" (admin_group `group_approval_admin`).
- `cannot_approve`: why THIS user cannot decide (not a seat holder; own request / independence rule `self`).
- `waiting_long`: active step waiting more than 5 working days → who, since when (info/problem).
Spot rule: dot when `stuck`, `manager_not_asked` or `waiting_long` would give a verdict; batch-safe (no N+1 storms;
limit 80 ids per call) and silent for records the user cannot see.
If something named here does not exist as described, do the nearest truthful thing and note it in the report —
never invent a reason the data does not prove.

### 3. Rpc contract (`models/payai_desk.py`, AbstractModel `payai.desk`; all `@api.model`, all S8)
- `rpc_status()` → `{enabled:bool, ai:bool, used:int, limit:int, subjects:[model,…]}`.
- `rpc_spot(res_model, ids)` → `{id: note}`.
- `rpc_look(res_model, res_id)` → `{ok:True, case_id, subject:{model,id,title,facts_line}, questions:[str ≤3],
  used, limit}` or `{ok:False, state:'no_access'|'unknown'|'gone', text}`. Creates the case row. No AI call.
- `rpc_ask(case_id, question)` → the answer dict below. Steps: run all checks for the subject (S3) → if AI is on
  and the user is under the limit: one call to the everyday model with the redacted findings + question, asking
  for strict JSON `{pick: <verdict code>|"none", sure: true|false, reply: "<one sentence, ≤40 words, only from
  the given facts>"}`; when `pick` is none or `sure` false and a hard-case model is set → ONE call to it with the
  same input; still none → state `unsure`. Validate the model's output: `pick` must be one of the codes present,
  else treat as none; `reply` is dropped if it contains a name or number that is not in the findings.
  Without AI (off, no key, error, over the limit): if exactly one `problem` verdict exists, answer with it
  (`model:'none'`); otherwise state `unsure` with the findings listed. Over the limit adds `limit_hit:True` and a
  plain line; never a dead end (the ticket and the findings stay available).
- Answer dict: `{case_id, state:'answer'|'unsure'|'no_access'|'gone', checks:[label,…], headline (reply or the
  verdict's reason), reason, facts:[{label,value}], fix_steps:[…], doors:[{key,label,allowed:bool,hub,spot,
  lock_text}], forward:{possible:bool, admin_label}, model:'everyday'|'hard'|'none', limit_hit, used, limit}`.
- `rpc_recheck(case_id)` → reruns the checks (no AI): `{fixed:bool, headline, facts}`; `fixed` when the verdict
  that was answered no longer holds.
- `rpc_step(case_id, kind, text)` → appends to the case's "already tried" list (client reports: opened a door,
  did a fix, said solved / not solved). `kind` in a fixed list; `solved` / `unsolved` set the case state.
- `rpc_forward(case_id)` → finds up to 3 active internal users of the case's `admin_group` in the user's company
  (S7), notifies them in the app (`message_notify` with the reason, facts and a link to the record/door; no
  e-mail when the database has outgoing mail off — never raise), marks the case `forwarded`, returns
  `{ok, names:[…]}`; `{ok:False, text}` when nobody qualifies.
- `rpc_case(case_id)` → the full case for the ticket (P4): question, answer, tried list, timestamps. Own cases
  only (administrators: all).

### 4. Case + usage (`payai.desk.case`)
Fields: `user_id`, `company_id`, `res_model`, `res_id`, `subject_title`, `question`, `state` (looking, answered,
unsure, solved, unsolved, forwarded, ticket), `answer_json`, `tried_json`, `model_used`, `ai_calls`, `tokens_in`,
`tokens_out`, `ticket_ref`. ACL: internal users read/write nothing directly (all through the rpcs, S7);
`base.group_system` reads all (for a later report). Record rule: own rows. Usage = number of AI calls by the user
in the current calendar month (company time zone is fine).

### 5. AI settings (`pb_payroll_ai_insights`)
- New fields on `payroll.ai.config`: `desk_enabled` (default True), `desk_model` (default `gpt-6-luna`),
  `desk_hard_model` (default empty = no step-up; offer the models already in the list, F14),
  `desk_monthly_limit` (default 100; 0 = no limit).
- New provider method that does not change existing signatures: `generate_json(messages, model=None,
  max_tokens=400)` → `{text, tokens_in, tokens_out}` (read the provider's usage block; cached tokens if given).
- Settings screen (F14 files): one new group **PayAI Desk** with four plain fields: "Use PayAI Desk" (switch),
  "Everyday model", "Model for hard questions" (with "None" = never step up), "Questions per person per month".
  One line of help each, very easy English, VI twins. Save + reopen must keep them. Keys stay untouched.

## Files
In scope: new `pb_payai_desk/**`; `pb_payroll_ai_insights` (config fields, provider method, settings panel/save,
`provider_settings.js` + XML, translations, tests). Must not touch: `pb_learn`, `pb_time_hub`, `pb_helpdesk`,
`pb_approval_config` and `biz_approval_workflow` (read only — if a small read helper is truly needed there, stop
and describe it in the report instead), vendored addons, `tools/`, `ops/`, `docs/` other than your report.

## Numbered checks (the checker will run these)
1. Module installs on a local database copy with no errors; upgrade of `pb_payroll_ai_insights` keeps existing
   keys, models and active flags.
2. S2 test: a user who cannot see a request → `rpc_look` gives `no_access`, `rpc_spot` omits it, no step/seat/event
   data in any return value. Same for a guessed id and for a record of another company.
3. S3 test: calling a check with a sudo environment is refused; an AccessError inside one check does not fail the
   answer and leaks no text.
4. S4/S8 tests: unknown model → `unknown`; a portal user → refused.
5. One test per approvals check building the real situation with the engine (manager without login → HR asked;
   no manager → stuck; stand-in; older path; own request; waiting long) and asserting the verdict code, the facts
   and the door + `allowed` for an HR manager versus a plain officer.
6. AI path with `_FakeProvider` (F18): everyday pick; step-up used exactly once when unsure; invalid pick → none;
   reply with an invented name dropped; names redacted in what the fake provider receives.
7. No-AI path: single problem verdict answers; none → `unsure`; over the limit → `limit_hit` and still useful.
8. Usage: AI calls counted per user per month; `rpc_status` reflects it; limit 0 = unlimited.
9. `rpc_recheck` reports `fixed` after the cause is removed; `rpc_forward` picks only users holding the group,
   never raises with mail off; `rpc_case` refuses another user's case.
10. Settings: four fields save and reopen; no "Odoo", no emoji; VI twins present; `.pot` updated where one exists.

Report: `docs/handovers/payaidesk/P2_REPORT.md` (R10), listing every place `sudo` appears in your diff and why.
