# PAYAI DESK P4 round-2 independent check

Checked the uncommitted `git diff` on base `4728afe61`. Proven on a local copy
`pdesk_p4c2` (dropped), including a 1440px Chrome look at the support card as a support-role user.

## LEAK — the client's Tenant administrator CAN read the note (report says it cannot)
`pb_hr_payroll_formula/models/api_transformation_rule.py:1300` runs a rule's
`python_code` through `safe_eval(..., mode='exec')`. The **Tenant administrator**
role (profile 18) carries `group_formula_manager` + `group_hr_payroll_user`,
which grant write on `hr.api.transformation.rule`. I created a rule
`result = str(env['pb.desk.ticket'].sudo().search(...).payai_support)` and fired it
with the ordinary `call_kw` method `hr.api.data.store.action_recompute_transformations`
(`api_data_store.py:466`) — `computed_data` came back holding the full note.
`.sudo()` ignores `NO_ACCESS`. The "Pay formula builder"/"Formula engine administrator"
roles (391/392) hold the same group; `base.group_system` does it via `ir.actions.server`.
So a role **less privileged than `base.group_system`** reads it, and P4_REPORT's
"The Tenant administrator role cannot" is wrong. This defeats D8/D9 for exactly the
Administrator role they name.
**Tightest fix (don't implement): the plaintext note must not sit in the client
database** — a role that can run sudo Python beats any field flag. Either store the
note only on the main site (relay at creation, store nothing on the client ticket),
or encrypt it with a platform-only key and decrypt in the inbox builder. It is an owner
call whether the client's own Administrator counts the same as `group_system` (already accepted).

## Everything else is clean (verified live, 5 roles: requester, HR lead, Tenant admin, formula viewer, system admin)
- **ORM field** (`desk.py:128`, `NO_ACCESS`): every role gets AccessError on `read`,
  `search_read`, `web_search_read`, `export_data`, `read_group`, `name_search`,
  `copy_data` — even after I opened `ir.model.access` on the ticket to all users. Absent from `fields_get`.
- **Command route**: note added only when `inbox = team and self._team()`
  (`desk.py:321,353`); `_team()` needs main-site DB + `pb.tenants` + `group_system`
  (`desk.py:184`). Every client role `team=True` → 403. All client snapshots clean; a client-forged `payai_support` key is ignored.
- **Input** (`desk.py:196-208`): server fetches via `self.env.uid` only; forged uid → 403.
  Forged `case_id` (`None`, `-1`, `10**30`, `[41]`, non-int, `'٤١'`, `' 41'`) all safe
  (regex `[0-9]{1,9}`). `support_note()` cleans + caps (facts ≤12, where ≤6; `plain()` strips tags).
- **Requester browser**: create returns only `{ids}`; `pb-desk-created` carries
  `case_id`/`reference`/`reply`; page HTML held no note text.
- **Support card** (`desk.js:439-450`): all values via `esc()`, no `innerHTML` of stored
  text; an injected `<img onerror>` was stripped by `plain()` and did not fire
  (`document.title` unchanged). EN+VI present, "Only the support team sees this." present.
  Looked at 1440px: amber card, lock icon, Reason/Facts/How to fix it/Where to change it,
  sits above the purple requester card. Renders correctly.
- **Tests**: pb_helpdesk suite 19 passed, 0 failed.
- **Rules**: no user-visible "Odoo", no emoji, no manifest version bump, no customer names.
  Only untracked non-docs file: `docs/design/payai-desk-poc.html`.

Builder copies `pdesk_p4` / `pdeskp4b`: **neither exists**. My `pdesk_p4c2` dropped; no screenshots saved to disk.

## Verdict
FIX FIRST — (1) correct P4_REPORT's false "Tenant administrator cannot" and get an owner
decision; the Administrator-readable note breaks D8/D9 for the role it names. The payload/ORM
hiding is otherwise correct and ships as built.
