# LEAVESETUP P1 — server foundation (handover to Opus)

Read first, in this order: `LEAVESETUP_DESIGN.md`, `LEAVESETUP_FACTS.md`, `LEAVESETUP_LEDGER.md` (same folder). The facts are verified — **do not re-derive them**;
if one turns out wrong, stop guessing, fix it in FACTS and note it in your report.
Work ONLY in the worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/leavesetup` (branch `leavesetup`). Never read or write `/Users/adity/Documents/GitHub/gitlocal`.

## 0. Scope and binding non-goals

**In scope:** everything in sections A–G below. Server only.

**Non-goals (binding):**
- No new screen, no change to any existing screen's layout. The only UI-adjacent change is G (the Matrix hides/locks managed workflows) and making the builder not crash on the new who mode.
- **No company is adopted** by any migration, hook or data file in this phase. `pb_lp_adopted` stays False everywhere; no `lp:` binding exists on any real database after upgrade.
- Do not change the seeded legacy "Time off" route, its conditions, or `_approval_seed_default`'s definition.
- Do not touch `leave-settings-review.html` or `docs/design/approval-matrix-poc*` (DESIGN R7).
- No release, no push to `origin/19.1`, no PENDING row. Commit on branch `leavesetup` only. Fable reviews section E, then releases.
- No `sudo()` to make an approval path work except the one seam in section E (LEDGER LS1).
- White-label: the word "Odoo" must never appear in any user-visible string (labels, errors, notices, `.po` msgstr). Technical identifiers are untouched.
- Plain words in every user-visible string: "kind of leave", "path", "stand-in", "part of the business" — never model or field names.

## A. Engine: who mode `adapter` (`biz_approval_workflow`)

1. `definition.py`: add `'adapter'` to `WHO_MODES` (:31). Shape `{'mode':'adapter','slot':<str>,'label':<str>}`. `normalise` keeps `slot`/`label`.
   `validate`: `slot` non-empty string else `bad_slot`; the part before the first `:` must be a key of `capabilities.get('slots', {})` else `unknown_slot`
   (capabilities reach `validate` the same way facts do for `unknown_fact` — follow that channel). Allowed on kinds `review`, `approve`, `notify`. Not allowed on `joint`/`any`.
2. `adapter.py` (the mixin): default `_approval_slot_uids(self, slot)` → `[]` and `_approval_slot_missing_reason(self, slot)` → a generic plain sentence.
3. `engine._resolve_step_people` (:423-526): branch for `adapter` → `record._approval_slot_uids(slot)`; drop inactive users and users failing `_can_hold_approval_seat`;
   nobody → the step blocks with code `slot_missing` and the record's reason (so `_cron_retry_stuck` re-tries it like any blocked step).
   Treat the result like `people` with `all=False` for independence (single person → no backup; several → any one).
4. Route sentence / `route_labels` / `summary`: an adapter step reads as its `label`.
5. Coverage and publish warnings: an adapter step is skipped by coverage exactly like a `manager` step (no `coverage_gap`, no `no_backup`).
6. Builder (`pb_approval_config/static/src/js/builder.js` + xml): a step whose who mode is `adapter` renders as a read-only chip with its label; it must not throw. No picker offers the mode.

## B. Engine: managed workflows

1. `biz.approval.workflow.managed_by = fields.Char(index=True)` — empty for everything that exists. Bump the engine version; AM137: the engine is upgraded first.
2. Facade (`pb_approval_config/models/matrix_facade.py`): every list, row, picker and count built from workflows or bindings ignores workflows with `managed_by` set and bindings pointing at one.
   The Matrix "Time off" row keeps showing the `'any'` company-wide binding (today's "first binding" at :275-277 must not pick an `lp:` one).
   `save_draft`, `publish`, binding writes and any "duplicate / archive" entry point refuse a managed workflow with a `UserError`:
   "This route is set from Leave set-up." (vi + id).
3. `seed_helper.lay` and any "first workflow of (company, process)" lookup: filter `managed_by = False` (LEDGER LS-G3).

## C. Path models

**Placement.** Models, compiler and the path-aware adapter overrides live in `pb_leave_setup` (it already extends `hr.leave.type` and overrides `hr.leave` — WF2 G102).
Check its manifest: it must hard-depend on `pb_timeoff`, `biz_approval_workflow` and the module that owns `pb.division`. Add what is missing **only if** that creates no dependency cycle
and every one of the five databases already has those modules installed wherever `pb_leave_setup` is (state the check in your report). If it cannot be done cleanly, stop and report — do not invent a third module.
Generic fixes (sections E, F1–F3) go in `pb_timeoff`.

**`pb.leave.path`** — `name` (Char, required, translate), `company_id` (required), `ready_key` Selection `manager|both|hr|none` (empty = an own path), `division_id` (m2o `pb.division`, optional),
`sequence`, `active`, `step_ids` (o2m), `workflow_id` (m2o `biz.approval.workflow`, readonly), `use_ids`.
Constraints (each a plain `ValidationError`, vi + id):
- C1 ready-made paths: name, steps, `ready_key`, `division_id` are immutable and they cannot be deleted or archived; exactly one per (company, ready_key).
- C2 an own path has 1–4 steps; `none` has 0. "Add at least one step. For leave nobody approves, use the ready-made "No approval" path."
- C3 no kind twice in a path, except `person`; the same person not twice.
- C4 name unique per company, case-insensitive. "Another path already has this name."
- C5 no two paths of a company with the same (step signature, division). "This asks the same people as "%s". Use that path instead." Signature = ordered kinds, with the person's user id for `person`.
- C6 `division_id` only on own paths; it cannot change, and the path cannot be deleted/archived, while any `use` row points at it. "Kinds are using this path. Move them off it first."

**`pb.leave.path.step`** — `path_id`, `sequence`, `kind` Selection `manager|manager2|head|hr|payroll|person`, `user_id`, `standin_user_id`.
- C7 `person` needs `user_id` and `standin_user_id`, different from each other, both internal active users, and the stand-in is not another `person` step of the same path.
  "Choose the person and a stand-in." / "The stand-in must be someone else."
- On-screen names (Selection labels, vi + id): "Their manager", "Their manager's manager", "Department head", "The HR team", "The payroll team", "A named person".

**`pb.leave.path.use`** — `company_id`, `leave_type_id`, `division_id` (empty = main), `path_id`. SQL unique (company, leave type, division) with the empty division handled (partial unique index or a Python constraint — NULLs are distinct in SQL).
- C8 path.company = company; leave type is the company's or shared.
- C9 main row → path has no division. Exception row → `path.division_id == division_id`, and a main row must exist.
- `effective_path(leave_type, company, division)` → exception for that division, else main, else empty recordset.

**`res.company`** — `pb_lp_adopted` (False), `pb_lp_long_on` (False), `pb_lp_long_days` (10, must be ≥ 1), `pb_lp_unpaid_on` (False), `pb_lp_payrun_on` (False).

**Seeding (idempotent, `_lp_ensure_company(company)`):** the four ready-made paths per company with their steps
(`manager`: [manager] · `both`: [manager, hr] · `hr`: [hr] · `none`: []), names "Manager only", "Manager, then HR", "HR only", "No approval" (vi + id);
a main `use` row for every leave type the company can see, from `leave_validation_type` (`hr`→hr, `manager`→manager, `both`→both, `no_validation`→none; empty → hr).
Call it from: a `post-` migration over all companies, the module's `post_init_hook`, `res.company.create`, and `hr.leave.type.create` (rows for that type).
It creates no workflow and no binding.

**Mirror (`leave_validation_type` ↔ main row), loop-guarded by a context key:**
- Main row written → the type gets none→`no_validation`, manager/both/hr→same, own path→`hr`.
- LS5: for a type shared by several companies, setting the main row to `none` in one company sets every company's main row to its own `none` path; moving one company off `none` moves the others to their `hr` path.
- `leave_validation_type` written on the type (old drawer, stock form, imports) → every company's main row for that type moves to the matching ready-made path.
  If the current main path is an own path and the incoming value is `hr`, leave it alone (that is the mirror's own value).

## D. Compiler, publisher, adoption

`pb.leave.path._lp_definition()` builds the definition per DESIGN §3 (table + tail), with `chain_shim` helpers where they fit:
- step keys stable: `'s%d' % step.id`; tail keys `'x_hr'`, `'x_pay'`; titles = the on-screen names (person: the person's name).
- safeguards: copy the `safeguards` block of the company's published legacy (unmanaged) leave route when there is one; else `route(...)` defaults with
  `escalate_days=hr.leave._approval_escalate_days()`, `escalate_role='hr_lead'`.
- `ready_key='none'` never compiles.

`_lp_publish()` (idempotent, per path): ensure the workflow (`managed_by='leave_path'`, name `"Time off · %s" % path.name`, same process/company);
if the published definition already equals the compiled one → nothing; else publish a new version with the `post-d1.py:79-107` pattern (FACTS §3), confirming every warning code.
On validation errors: unlink the draft and raise — never leave a half-made route.
Triggered by: step/person changes on an own path of an **adopted** company, and by adoption. Un-adopted companies get no workflow.

`res.company._lp_adopt()`: `_lp_ensure_company` → `fill_role_from_group(company,'hr_lead',OFFICER_GROUP)` (as the seed does) → `_lp_publish()` every non-none path →
ensure one binding per path (`scope_key ''`, `kind_key 'lp:<id>'`, `mode 'follow'`) → `pb_lp_adopted=True`. Requires the company to be engine-managed for leave
(an active unmanaged `leave` binding); if not, run the existing seed first.
`_lp_unadopt()`: end the `lp:` bindings (archive, do not delete history), `pb_lp_adopted=False`.
`_lp_legacy_is_default()` → True when the company's published unmanaged leave route has exactly the two seeded steps with the seeded who + conditions (ignore titles and safeguards). P2 uses it; P1 tests it.
A new own path on an adopted company gets its workflow + binding at once; deleting an unused own path archives its binding and workflow.

## E. Recording seam — `pb_timeoff/models/hr_leave_approval.py::_approval_apply` (security; Fable reviews this diff)

Generalise the portal-supervisor branch (:418-438). Let **C** =
`request.state == 'approved'` and `request.res_model == 'hr.leave'` and `request.res_id == self.id` and the included `approve`/`joint` steps are non-empty and all `done`
and `self.env.uid` is the `acting_user_id` of an approved seat on the LAST of those steps.

- C true → record with `leave.sudo()` + the existing `_pb_completed_leave_route=(_PORTAL_ROUTE_APPLIED, self.id)` context (so `_check_double_validation_rules` skips),
  for internal and portal users alike; `first_approver_id` = the employee of step 1's single approver when there is one (existing rule). The chatter must still name who approved
  (check what stock writes under sudo; if it attributes the approval to the superuser, post a plain note naming the acting user).
- C false → today's code path, byte-for-byte behaviour (fast lane, direct callers).
- The sentinel stays module-private. No new context key that RPC could set. Python constraints and `rize_policy` checks still run (do not add `tracking_disable` or constraint-skipping context).
- Keep the existing `UserError` wrapper for genuine failures (e.g. a leave-policy refusal) but its wording must still make sense: the person IS allowed now, so say what the check refused.

## F. Adapter

**In `pb_timeoff` (generic):**
1. `_approval_skip_manager_uids` override: `employee.parent_id.parent_id.user_id` (active), no dependency on `employee.user_id`.
2. `_leave_unpaid`: use `pb_pay_treatment` when the field exists and is decided (`unpaid` → True, `paid`/`partly paid` → False), else the name/code words — same rule as `_kind_unpaid` (`timeoff_request.py:407-419`); share one helper.
3. `_leave_over_cutoff`: ignore `cancel` runs; count a run only if it has at least one payslip of the leave's company (through the run's payslips; state exactly what you used). A run with no payslips does not count.
4. **Blocked-route guard** in `action_approve`/`action_refuse`: an engine-managed leave whose open request has no active step (blocked) is no longer approvable through stock by an ordinary officer.
   Members of `hr_holidays.group_hr_holidays_manager` keep the stock path (they are the people who fix a stuck route); anyone else gets
   "This request is waiting for an approver to be set. Ask whoever looks after approvals." (vi + id). Check `pb_me_team/tests/test_p8_stuck_leave.py` still holds or is updated deliberately.
5. **Tell payroll (LS7)**: after `create`, a leave that stock validated on the spot (`no_validation`) and for which `_leave_over_cutoff()` is true sends ONE in-app notice to the company's
   `payroll_mgr` holder (and backup if any) — clone the mechanics of the existing "Tell HR when it is" alert (`pb_backdate_alert`); no email dependency (tenants have outgoing mail off by design).
   Nobody holds the role → nothing, no error. Text (vi + id): "%(who)s is taking %(what)s, %(dates)s, in a month whose pay is already being worked out. Nobody needed to approve it."

**In `pb_leave_setup` (path-aware, on `hr.leave`):**
6. `_approval_context`: `super()`, then with `path = effective_path(type, company, division)` (division from the scope the super already worked out):
   - path found and not `none` → `kind_key = 'lp:%d' % path.id`; add the five `lp_*` bool facts (DESIGN §3). Keep every existing fact.
   - no path → untouched.
   One helper returns, per relative step, `ok | missing | duplicate`: missing = nobody / inactive / is in `maker_uids ∪ subject_uids`; duplicate = same user as an earlier included step of this path.
7. `_approval_capabilities`: add the five facts (labels, vi + id: "The person has a manager who can approve", "…a manager above their manager…", "…a department head…",
   "An extra HR check applies", "An extra payroll check applies") and `slots = {'head': …, 'person': …}`.
8. `_approval_slot_uids(slot)`:
   - `head` → `employee.department_id.manager_id.user_id`.
   - `person:<step id>` → the step's person, **or the stand-in** when the person is inactive, is in `maker_uids ∪ subject_uids`, or has a validated leave covering today.
     If the stand-in is itself unusable (inactive / conflicted) fall back to the person when usable, else `[]` (blocks, retried hourly). A deleted step → `[]`.
   `_approval_slot_missing_reason` → plain sentences naming the person/department (vi + id).

## G. Tests (numbered; all must pass, plus the named baselines unchanged BY NAME)

New suite `pb_leave_setup/tests/test_leavesetup_p1.py` (`post_install`, tag `leavesetup`), engine tests in `biz_approval_workflow/tests/`, facade tests in `pb_approval_config/tests/`.

Engine / facade
1. `adapter` step validates; missing slot → `bad_slot`; undeclared slot → `unknown_slot`; on `joint` → `bad_who`.
2. `adapter` step resolves the uid the record returns; an inactive uid is dropped.
3. Nobody returned → request `blocked`, code `slot_missing`, reason = the record's sentence; after the record can answer, `_cron_retry_stuck` moves it on.
4. A managed workflow is absent from the Matrix board/rows/pickers; the Time off row still shows the `'any'` binding when `lp:` bindings exist.
5. Facade `save_draft` / `publish` on a managed workflow raise the "set from Leave set-up" error.
6. `seed.lay` for `leave` on a company that has managed workflows still finds the unmanaged one and does not re-publish.

Models
7. `_lp_ensure_company` twice → exactly four ready-made paths, one main row per visible leave type, values match `leave_validation_type`; no workflow, no binding.
8. C1–C9 each raise (one sub-test per constraint).
9. Mirror out: main row → own path ⇒ type `hr`; → `none` ⇒ `no_validation`; back to `both` ⇒ `both`.
10. Mirror in: writing `leave_validation_type='manager'` on the type moves every company's main row; writing `hr` while on an own path leaves it.
11. LS5 with a shared type and two companies, both directions.
12. A new company and a new leave type get their rows.

Compiler / adoption
13. Definition of each ready-made path and of an own path [manager, head, person] matches DESIGN §3 exactly (steps, conditions, tail), and validates.
14. `_lp_adopt` twice → one workflow + one published version + one `lp:` binding per non-none path; nothing duplicated; `_lp_unadopt` archives the bindings and the legacy route answers again.
15. Editing an own path's steps on an adopted company publishes a new version; an identical save publishes nothing.
16. `_lp_legacy_is_default`: True on the seed; False after a step is removed or a condition changed.
17. Un-adopted company: a leave of a `both` type goes through the legacy route exactly as before (step titles + count identical to the pre-change behaviour).

Runtime on an adopted company (approve through `action_approve`, G16)
18. Manager only: manager approves → `validate`; the manager holds NO officer rights (this is the old stuck case).
19. Manager, then HR on a `both` type: two decisions, leave stays `confirm` between, ends `validate`.
20. HR only; and No approval (validated at create, no request exists).
21. No manager on record + Manager only → the HR step is the only included step.
22. Own path [manager, manager2] for an employee with NO login → both resolve (F1).
23. Own path with `head`: resolves the department manager; head == manager → the head step drops as duplicate and HR is NOT added.
24. Named person approves without any hr_holidays group → `validate` (section E). Then: the named person is the asker → the stand-in is seated; the person is on validated leave today → stand-in; person inactive → stand-in; both unusable → blocked `slot_missing`.
25. Exception: kind main = Manager only, division X → own path [manager, manager2]; an employee in X gets two steps, one outside X gets one.
26. Long-leave switch: 11 days on Manager only → HR added; 10 days → not; on Manager, then HR → HR not asked twice.
27. Unpaid switch reads `pb_pay_treatment` (a kind marked Unpaid whose name does not say so → HR added; a kind named "unpaid" but marked Paid → not).
28. Payroll switch: leave in a month with a non-draft, non-cancelled run of the SAME company → payroll step; a run of another company → none; a cancelled run → none.
29. Every route of every path always includes at least one approve step for an employee with no manager, no head, no manager2 (no fast lane): assert the request is `pending`, never `approved` at submit.

Security / guards
30. Section E negative: a user with no seat calling `_approval_apply` on a pending request does not validate the leave; a user holding a seat on a NON-last step cannot record; passing `_pb_completed_leave_route` through `with_context` from a test as a plain tuple of look-alike values does not skip the check.
31. Blocked-route guard: an ordinary officer cannot stock-approve a blocked leave; a time-off administrator can; refuse mirrors it.
32. Tell payroll: `no_validation` leave over the cutoff → exactly one notice to the payroll holder; not over the cutoff → none; no holder → none and no error.
33. Leave-policy refusal at the final apply (use the existing `rize_policy` fixture pattern) still refuses under the seam and the message names the check, not the person's rights.

Words
34. Every new msgid has vi_VN and id_ID entries that load (use the existing translation test pattern of the module); no user-visible string contains "Odoo".

## H. Verify, then report

1. Local run per FACTS §5 with `-u biz_approval_workflow,pb_approval_config,pb_timeoff,pb_leave_setup,pb_me_team` and the same list in `--test-tags`.
   Run the baseline FIRST on an untouched copy (export only what you need — G55) and compare failures BY NAME.
2. Upgrade-only run on a fresh copy: 0 errors, and SQL proof: four ready-made paths per company, one main row per (company, visible type), **zero** managed workflows, **zero** `lp:` bindings, `pb_lp_adopted` false everywhere.
3. Read-only look at the live server (no writes, no restart): for each of `payobook, payobook_template, p0clone, rize, sudima` list per company — active leave bindings (scope, kind), the published leave workflow's step count/conditions,
   whether it would count as default-equivalent, the number of leave types per `leave_validation_type`, and whether `payroll_mgr` and `hr_lead` have a holder. This decides P2's adoption. If you cannot reach the server read-only, say so and skip.
4. Clone check on the server (`ops/claude_clone.sh up`, then `drop`): upgrade the five modules on the clone with 0 errors and repeat the SQL proof of step 2. Do not leave the clone running (it is internet-reachable).
5. Bump manifests; commit feature-scoped commits on `leavesetup` (messages in full technical language). Do NOT push to `19.1`.
6. Self-review against this handover, then write `docs/handovers/leavesetup/LEAVESETUP_P1_REPORT.md`:
   - test table (34 rows: pass/fail + where), baseline comparison by name, the upgrade + clone proof;
   - **the full final text of `_approval_apply` and `_check_double_validation_rules`** and a paragraph on what stock writes to the chatter under the seam;
   - the live-server table of step 3;
   - every deviation from this handover and why; every new gotcha (also append it to `LEAVESETUP_LEDGER.md`);
   - module placement decision (C) and the dependency check;
   - what P2 needs to know (method names + signatures of the path API).
