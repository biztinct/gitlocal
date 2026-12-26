# LEAVESETUP — verified plumbing facts (do not re-derive)

Read at `a52631b55` (origin/19.1, 12 Dec 2026) in the worktree `gitlocal-worktrees/leavesetup`.
**Never read `/Users/adity/Documents/GitHub/gitlocal`** — that checkout is ~480 commits stale.
If a line number has drifted, grep the quoted name; the fact stands.

Short names used below:
- **adapter** = `pb_timeoff/models/hr_leave_approval.py`
- **definition** = `biz_approval_workflow/models/definition.py`
- **engine** = `biz_approval_workflow/models/engine.py`
- **facade** = `pb_approval_config/models/matrix_facade.py`
- **setup** = `pb_leave_setup/models/leave_setup.py`

Ledgers every handover in this programme inherits (read the rules, not the history):
`AGENTS.md`, `CLAUDE.md`, `docs/handovers/APPROVAL_MATRIX_LEDGER.md` (AM…), `docs/handovers/approvals-p8/APPROVALS_P8_REPORT.md`,
`docs/handovers/groupings/GROUPINGS_LEDGER.md` (GQ…), `docs/handovers/timeoff2/TIMEOFF2_LEDGER.md` + `TIMEOFF2_FACTS.md` (F…/G…/R…),
`docs/handovers/leavepolicy/LEAVEPOLICY_LEDGER.md` (LP…), `docs/handovers/workflow2/WF2_LEDGER.md`, `docs/handovers/settingsflow/SETTINGSFLOW_LEDGER.md` (SF…),
`docs/handovers/tiers/TIERS_LEDGER.md` (T-R11 portal seams), `docs/design/GUIDED_STUDIO_STANDARD.md`.

## 1. The two places that decide who approves leave today

**1.1 The kind's "Who approves it"** — drawer `pb_leave_setup.KindDrawer` (`pb_leave_setup/static/src/xml/leave_setup.xml:209`, field at :299),
screen `pb_leave_setup/static/src/js/leave_setup.js` (client action `pb_leave_kinds`, `FIELDS` :35-40), server `pb.leave.setup` in setup
(`get_board`, `get_kinds_page` :497, `get_kind` :536, `_clean` :611, `save_kind` :764, `_switch` :805, `set_active` :815).
It writes `hr.leave.type.leave_validation_type` directly (setup:656-660). Options (setup:216-219):
`hr` "The HR team" · `manager` "Their manager" · `both` "Their manager, then HR" · `no_validation` "Nobody (approved at once)". New kind defaults to `hr`.
Other drawer fields: `request_unit`, `pb_ls_hr_only`, `pb_backdate_ok` + `pb_backdate_alert`, `support_document`, `pb_pay_treatment`,
`pb_paid_fraction`, `pb_pay_funding`, `pb_employer_paid_fraction`, `requires_allocation`, `pb_ls_earning`, `pb_ls_days_per_year`, … (`pb_leave_setup/models/leave_type.py`).
`hr.leave.validation_type` is a related, `readonly=False` field: writing it on a leave writes the TYPE (stock `hr_leave.py:150`).

**1.2 The route** — one workflow "Time off" per company, seeded by `_approval_seed_default` (adapter:640-669): step "Their manager"
(condition `validation_type in ['manager','both']`) then "HR lead" (role `hr_lead`, condition `validation_type in ['hr','both']`),
`route(... escalate_days=…, escalate_role='hr_lead')`, bound `scope_key ''`, `kind_key 'any'`. Process record `pb_approval_config/data/processes.xml:235-242` (key `leave`, model `hr.leave`).

**1.3 Known defects in how the route screen shows this** (builder `pb_approval_config/static/src/js/builder.js`, `…/xml/builder.xml`):
the condition control only offers "is yes"/"is no" (builder.xml:264-268) so an `in [...]` condition reads "is yes"; picking a value stores a bool with `op:'in'`
and publish fails `value_not_list` (definition:514); "Try an example" starts with `facts:{}` (facade:684-695) so both steps drop and it says
"No step applies… applied immediately and recorded" (engine:295-299).

## 2. Runtime bridge (adapter)

- `LEAVE_PROCESS_KEY='leave'`, `ENGINE_APPLY`, `OFFICER_GROUP`, `UNPAID_WORDS/CODES` :36-55.
- `_leave_engine_managed` :104 — true iff the leave's company has ANY active `leave` binding. No binding → stock approval ladder.
- `create` :491-515 — stock create first (a `no_validation` type is validated on the spot by stock, `hr_holidays/models/hr_leave.py:894-897`, and never reaches the engine);
  then every leave still `confirm` and engine-managed goes to `engine.submit`. **A submit failure is swallowed and logged** (leave stays `confirm`, stock-approvable).
- `_approval_context` :155-205 — `scope_keys = ['division:<id>', '']` (division from `pb.division.division_for(employee.department_id, date)`, soft `env.get('pb.division')`);
  `kind_key = leave_type.leave_validation_type or 'any'`; facts `days` (decimal), `leave_type` (char, the TRANSLATED name), `is_unpaid` (bool), `overlaps_payroll_cutoff` (bool),
  `validation_type` (selection); `maker_uids = {create_uid, employee.user_id}`; `subject_uids = employee.user_id.ids`; `amount 0.0`.
- `_approval_capabilities` :209-231 — the facts above + `kinds` (manager/hr/both/no_validation) + `scope_levels [Division]`, `manager_mode True`.
- `_leave_unpaid` :129 — name/code words only; **ignores `pb_pay_treatment`**. (`pb.timeoff._kind_unpaid`, `pb_timeoff/models/timeoff_request.py:407-419`, reads both.)
- `_leave_over_cutoff` :137 — any `hr.payslip.run` covering the first day with `state != 'draft'`; **no company filter** (`hr.payslip.run` has no `company_id`) and **counts cancelled runs**.
- `_approval_manager_uids` :254 — `employee.leave_manager_id or parent_id.user_id`. There is NO `_approval_skip_manager_uids` override: the default
  (`biz_approval_workflow/models/adapter.py:194-203`) goes through `employee.user_id`, so an employee with no login finds nobody.
- `_approval_apply` :413-455 — runs stock `action_approve(check_state=False)` then, if `validate1`, `action_approve(check_state=True)` **as the last approver**.
  If that user lacks hr_holidays rights (validate1 needs the leave manager or officer; validate needs the officer group — stock `hr_leave.py:909-919`, 1097-1106) it raises
  "This time off is approved, but %(who)s is not allowed to record it…" → the engine keeps the request `approved` with a `block_reason` and the leave stays `confirm`.
  **Portal-supervisor exception** (:418-438): when `env.su` + share user + request approved + all approve/joint steps done + the user holds an approved seat on the last step,
  context `_pb_completed_leave_route=(_PORTAL_ROUTE_APPLIED, self.id)` makes `_check_double_validation_rules` (:404-411) skip, and `first_approver_id` is set from step 1's approver.
  The marker is a module-private sentinel, not forgeable over RPC.
- `action_approve` :583-604 — one press = `engine.decide(request.id, step.key, 'approve')` on the active step. **A leave whose open request has no active step
  (blocked) falls through to stock approve** — the route can be bypassed. `action_refuse` :606 mirrors it.
- No `_approval_advance`: the leave stays `confirm` through the middle steps.
- Seats: `seat_user_ids` :97; read-only rule `leave_rule_seat` (`pb_timeoff/security/pb_timeoff_security.xml:18-28`).
- Entry points: employee self-service `pb.ess.workforce.apply_leave` (`pb_ess_workforce/models/ess_workforce.py:856-908`, `hr.leave.sudo().create` — uid stays the employee);
  HR "apply for someone" `pb.timeoff.apply_on_behalf` (`pb_timeoff/models/pb_timeoff.py:819-876`, as the officer).
- Fast lane: when no step is included `submit` approves at once and applies as the submitter (engine:1233); from self-service that is superuser → validated with nobody signing.

## 3. Engine vocabulary (definition / engine)

- Definition: `{'schema_version':1,'steps':[…],'tiers':{…},'safeguards':{independent, self_exception, repeated, evidence, due, late}}` (definition:58-98).
- Step: `{'key','kind','title','who':{…},'min_amount','condition'}`. Kinds: `review, approve, joint, any, notify, fast` (:27). **One condition per step**, a single dict
  `{'fact','op','value'}`, ops `eq ne gt gte lt lte in not_in`; a missing fact = false (:533-535); facts must be declared by the model's capabilities (`unknown_fact`).
- Who modes (:31): `role` (`scope` company|area|grouping), `manager` (`missing_manager` None|'stop'|'next' — 'next' only on a `review` step followed by an unconditional role/people/team approve step, :323-333),
  `skip` (manager's manager), `people` (`user_ids`, `all`), `team`, `country`, `preparer` (notify only). **No department-head mode. No named-person-with-stand-in.**
- `notify` steps: fire at SUBMIT wherever they sit, and **their condition is ignored** (engine:1281-1283, 1295-1302).
- Resolution `_resolve_step_people` engine:423-526. Nobody found → step `blocked`, request `state='blocked'` + `block_reason` (codes `person_missing`, `manager_missing`, `no_people`, `person_inactive`, …).
  Hourly `_cron_retry_stuck` (:1943-1975) re-tries blocked requests, all-or-nothing.
- Independence: `_conflict_kind` (:657-664) checks submitter, makers, subjects. A single holder swaps to a clean backup, else KEEPS the seat with a `conflict_no_backup` note (pending, not blocked) (:680-745).
  A group drops conflicted members (`_conflict_pool` :747-797). `repeated:'different'` only handles single-person steps (:835-857).
- People: `biz.approval.role` (`key, name, fallback_to_company, is_pool`), `biz.approval.responsibility` (`company_id, role_key, scope_key, user_id, backup_user_id, pool_user_ids, dates`).
  A backup is used ONLY on conflict, repeated person, or late hand-over — never for absence. `biz.approval.delegation` is manual and time-boxed.
  Roles (noupdate XML `pb_approval_config/data/roles*.xml`): `hr_lead` (GROUP since P8, no company fallback), `payroll_mgr` (ONE holder + backup), `finance`, `director`, `budget`, …
- Binding (`biz_approval_workflow/models/binding.py:24-46`): `company_id, process_id, scope_key, kind_key ('any'), workflow_id, mode follow|pin|paused, dates`. No tie on (company, process, scope_key, kind_key) (:49-69).
  `_resolve_binding` (engine:61-156): walk `scope_keys` then `''`; within a rank an exact `kind_key` beats `'any'`; if a rank only holds OTHER kinds, go on to the next rank; **scope outranks kind**.
  `kind_key` is honoured end-to-end by the engine (`tests/test_routing.py:39-40`) but **no production code creates a non-'any' binding** (`seed_helper.py:273`, facade:2240, `pb_approval_config/models/seed.py:285`);
  the Matrix row shows only the first company-wide binding (facade:275-277); `seed.lay` takes the FIRST workflow of (company, process) and looks for a `''` binding without filtering by kind (`seed_helper.py:170-278`).
- Workflow/version (`workflow.py`): `biz.approval.workflow` (`name, company_id, process_id, owner_user_id, active, parent_workflow_id`; no owning-module marker);
  versions `draft|published|superseded|archived`; published versions are frozen.
- Publishing from code — the precedent is `pb_timeoff/migrations/19.0.1.4.1/post-d1.py:79-107`: new draft version (revision max+1) →
  `engine.with_user(Seed.publisher_for(company)).sudo().with_context(approval_skip_coverage=True).validate_for_publish(id)` → on errors unlink the draft → else
  `publish(id, draft.draft_revision, None, reason, [w['code'] for w in warnings])`. Helpers `manager_step`, `role_step`, `route` in `chain_shim.py:105-157`.
- Groupings (`pb_group/models/pb_grouping.py`): leave scope keys carry divisions only; a `unit:<id>` binding can never match a leave. "Part of the business" for leave = `pb.division`.

## 4. Settings screens (for P2/P3; facts from the first study)

- Workforce › Settings page: `pb_settings/static/src/js/settings_studio.js` (+ `…/xml/settings_studio.xml`), sections in `workspace_settings.js:32`.
  Step words `"leave_kinds/leave_kinds": W("Which kinds of leave do people take?", …)` at `settings_studio.js:184-185`; `approvals: W("Who signs off what?", "One route per process.")` :104.
- "Needed first" list `pb_settings/models/setup_progress.py:62`; `_done_leave_kinds` :304-305.
- **Dead links**: the "THIS AREA" card (`settings_studio.xml:168-184`) calls `jump(n)` (`settings_studio.js:906-909`) → `studio.go(step.key)`, but the middle is drawn by `t-if="doneCard"` first
  (`settings_studio.xml:55`, `doneCard = firstTime && live` js:438), so the "is set up" card stays on top.
- **Old table**: `INPLACE["leave_kinds/leave_kinds"] = {kind:"list", list:"leave", more:true}` (`pb_settings/static/src/js/settings_inplace.js:99`), adapter `LISTS.leave` :580-636 —
  a second screen over the SAME `pb.leave.setup` methods (name / days / pay / on only). "More options" opens the full Kinds of leave screen.
- Other leave screens: Leave policies list + studio (`pb_leave_setup/static/src/js/policy_home.js`, `policy_studio.js`, model `pb_timeoff/models/rize_policy.py`), Public holidays / Holiday calendar (`pb_timeoff`),
  Set up Workforce step 5 (`pb_workforce_setup/static/src/js/setup_studio.js:65`).
- Policy checks that run at the final apply: `rize_policy.py:1121-1124`, 1143-1153, 1164-1166, 1179-1202.

## 5. Tests and how to run them

- Leave adapter: `pb_timeoff/tests/test_leave_approval.py` `TestLeaveApproval` (`post_install`), `q05a…q05h` (`q05e` = no_validation never reaches the engine; `q05f` = "approved but could not be carried out").
  Engine: `biz_approval_workflow/tests/` (`common.py` fixtures `_clear_seeded`, `bind`). Facade: `pb_approval_config/tests/` (`MatrixCase` in `common.py`). Stuck leave: `pb_me_team/tests/test_p8_stuck_leave.py`.
- Local run from the worktree (TIMEOFF2_FACTS F10): copy `sf_t2_base`, always pass `--addons-path` (the conf points at the stale checkout):
  ```
  createdb -h localhost -U odoo -O odoo -T sf_t2_base <copy>; cp -R ~/odoo19/data/filestore/sf_t2_base ~/odoo19/data/filestore/<copy>
  ~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf \
    --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
    -d <copy> -u <mods> --test-enable --test-tags /<mod>,... --http-interface=127.0.0.1 \
    --http-port=18861 --gevent-port=18862 --max-cron-threads=0 --stop-after-init --log-level=test
  ```
- Server clone for the final check: `ops/claude_clone.sh up|status|tunnel|stop|drop` (copy of p0clone, port 8099, no crons) — AGENTS.md:39-40.
- Gotchas: post-install tests run only for modules in `-u` (LP17); compare baselines BY NAME (pre-existing failures: `TestLeaveRules` ×6, `TestTimeoff.test_03/05`, the December-only holiday test — F11);
  `assertRaises` takes one class (AM15); `env.user` is the inactive root, seat `base.user_admin` (AM102); a new company gets the leave route (G15) and a suite that builds its own route must end the seeded one (AM95);
  no fixed dates, a leave must fall on worked days (AM99); approve through `action_approve` (G16); never `git stash` during a run (GQ25); overrides take `*args, **kwargs` (WF2 G101).
- Translations: vi_VN + id_ID for every new user-visible string; an entry needs `#. module:`, `#. odoo-python|javascript`, `#: code:addons/<m>/…:0`, appended as TEXT (never `polib.save()`);
  must also be in the `.pot` where the module has one (`pb_approval_config`, `pb_leave_setup`, `pb_group` do; `biz_approval_workflow`, `pb_timeoff` do not); a bad comment line kills the whole upgrade (AM146).
- Versions/release: bump every touched manifest; engine column changes → the engine is upgraded first (AM137); ship seeding in three places — `post-` migration, `post_init_hook`,
  and `pb_approval_config`'s `end-` relay (AM70/75/91/150); five databases `payobook, payobook_template, p0clone, rize, sudima`; never `abm`.
