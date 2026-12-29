# PAYAIPRIVACY — shared facts for every worker

Goal: close the privacy gaps in PayAI before any accounting (revenue) figure is added to it.
Owner decisions, 29 Dec 2026 (Sydney):
- Route: Fable writes the fix (security stays with the orchestrator); workers search and check.
- Scope: fix everything about WHO CAN READ / CHANGE / DELETE WHAT (class `access`). A gap whose fix
  would change what PayAI answers for a person who is allowed to ask (class `answer-changing`) is NOT fixed now: it goes to the owner
  as a plain choice.
- Release: nothing is released without the owner's word.

## Where to read

- Working copy: `/Users/adity/Documents/GitHub/gitlocal-wt-payaiprivacy` (branch `payai-privacy`,
  cut from `origin/19.1` at 8b0fd4293). Read ONLY here. The folder `/Users/adity/Documents/GitHub/gitlocal`
  is hundreds of commits behind: never read code there.
- PayAI modules: `pb_payroll_ai_insights` (chat, answers, dashboards, alerts, report wizard, AI providers),
  `pb_payai_actions` (commands: `payai/runner.py`, `registry.py`, `resolve.py`, `gate.py`, `actions_*.py`),
  `pb_payai_desk`, `pb_me_payai` (employee pages), `pb_training_payai`, and the helper drawer in `pb_learn`.
- Payroll base rules live in `om_hr_payroll`, `pb_hr_payroll_base` and friends.

## Platform facts (Odoo 19) — do not work these out again

- `base.group_user` (every internal user) implies `pb_payroll_ai_insights.group_payai_user`
  (`pb_payroll_ai_insights/security/payroll_ai_security.xml`, last `<data>` block). So "PayAI user"
  means every signed-in staff member, not a payroll role. (Live check, 29 Dec: true on five
  databases; on `payobook` the implication is absent and 24 of 215 internal logins lack the role.)
- `ir.model.access.csv` rows grant model-level CRUD per group. `ir.rule` rows restrict records.
  Global rules (no group) are AND-ed; group rules are OR-ed across the user's groups.
  A model with a CSV row and NO rule is fully open to that group.
- Rules and ACLs do not apply under `sudo()` or to raw SQL (`self.env.cr.execute`).
- Any method of a model whose name does not start with `_` can be called by any signed-in user through
  the web client's `call_kw` route, with arguments of the caller's choice (record ids included).
  Odoo 19 has `@api.private` to block this. A public method that uses `sudo()` or takes an id and
  browses it without an access check is a hole.
- Records in a `noupdate="1"` data block are NOT rewritten on module upgrade. Changing such a rule in
  XML does nothing on the six live databases unless a migration script or a non-noupdate record does it.
- Multi-company: `company_ids` in a rule domain is the set of companies the user has ticked;
  `self.env.companies` is the same in code; `self.env.company` is the current one.

## Known gaps (verified by the orchestrator in code at 5a189d073; confirm, then look further)

1. `payroll.ai.message`: CSV row gives `group_payai_user` read/write/create/delete and there is no
   `ir.rule` on the model. Every internal user can read, change and delete every saved PayAI message.
2. `pb_payroll_ai_insights/models/payroll_data_query.py`: payslip queries carry no company filter;
   payslip record rules for payroll officers / managers are `[(1,'=',1)]`.
(Two further known gaps of the answer-changing class were listed here for the workers; they are
not fixed by this change and are kept outside this public repository, with the owner's choices.)

## Rules for every worker

- Read-only. Do not edit, create or delete any file. No git commands that change anything. No server,
  no ssh, no network, no database. Do not start other agents.
- No customer data, names or credentials in your output.
- Evidence is a path relative to the working copy plus a line number, and the few words on that line.
- Never report something as confirmed that you did not read in the code yourself.
