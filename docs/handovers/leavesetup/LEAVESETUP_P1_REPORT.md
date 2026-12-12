# LEAVESETUP P1 — report (Opus, 12 Dec 2026)

Branch `leavesetup` (worktree `gitlocal-worktrees/leavesetup`), rebased on `origin/19.1` `22a2c63fa`. **Not pushed, not released,
no PENDING row.** Phase is dark: no company adopted, no screen, `pb_lp_adopted` false everywhere.

Commits (feature-scoped):

| Commit | What |
|---|---|
| `9f91cefa2` | engine: who mode `adapter`, `biz.approval.workflow.managed_by`, seed helper filters (biz_approval_workflow 19.0.1.12.0) |
| `441807476` | Matrix hides / refuses managed routes, builder chip (pb_approval_config 19.0.1.15.0) |
| `485936b85` | time off: recording seam (E), F1–F5, q05f rewritten (pb_timeoff 19.0.1.24.0) |
| `92b8e709f` | leave approval paths: models, mirror, compiler, adoption, adapter, migration, tests, vi/id (pb_leave_setup 19.0.1.4.0) |
| (report commit) | this report + ledger LS-G6…LS-G12 |

`pb_me_team` is unchanged (its stuck-leave test still passes as written) — no bump.

## 1. Tests

Local runtime, `sf_t2_base` copies, the FACTS §5 command with
`-u biz_approval_workflow,pb_approval_config,pb_timeoff,pb_leave_setup,pb_me_team` and the same five `--test-tags`.

Final run (`ls_p1_final`, fresh copy, code `92b8e709f`): **682 tests, 10 failed + 10 errors — every one of them a baseline name
or a layout-only name (below); no new failure.**

| module | tests (before → after) |
|---|---|
| biz_approval_workflow | 119 → 124 |
| pb_approval_config | 237 → 242 |
| pb_leave_setup | 100 → 130 |
| pb_me_team | 31 → 31 |
| pb_timeoff | 307 → 307 |

### 1.1 The 34 numbered tests — all pass

| # | Test | Where | Result |
|---|---|---|---|
| 1 | adapter step validates; `bad_slot`; `unknown_slot`; `bad_who` on joint/any; label in route words; publish check + coverage skip | `biz_approval_workflow/tests/test_leavesetup_adapter.py::test_01` | pass |
| 2 | resolves the uid the record names; inactive dropped | `…::test_02` | pass |
| 3 | nobody → blocked, `slot_missing`, record's sentence; `_cron_retry_stuck` moves it on | `…::test_03` | pass |
| 4 | managed route absent from Matrix rows/panel/pickers/bulk; Time off row keeps the `'any'` binding; builder / scheme binding refused | `pb_approval_config/tests/test_leavesetup_managed.py::test_04` | pass |
| 5 | `save_draft` / `publish` on a managed route raise "This route is set from Leave set-up." | `…::test_05` | pass |
| 6 | `seed.lay` for leave finds the unmanaged route, re-publishes nothing; "no approval needed" ends only the company's own binding | `…::test_06` | pass |
| 7–34 | as numbered in the handover | `pb_leave_setup/tests/test_leavesetup_p1.py::test_07 … test_34` (C1–C9 are sub-tests of test_08) | pass (28/28) |

Test 18 also proves the chatter: the tracking message of the validation is authored by the approving manager (no officer rights).
Test 30 covers: no seat + pending request → nothing recorded; a seat on a NON-last step of an approved-looking request → refused
with the old wording; a look-alike `_pb_completed_leave_route` tuple (`('x', id)` and `(object(), id)`) opens nothing; the
last-step holder then records it.

### 1.2 Baseline compared BY NAME

Baseline = the untouched five modules (`git archive` of `7bb115b15`, G55) ahead in the addons path, on `ls_p1_before`:
648 tests, 8 failed + 14 errors, 22 names.

After (final run): 20 failing names. Compared by name:

* **Same names as the baseline (18):** `TestHolidaysFacade.test_a_company_with_a_calendar_can_be_given_a_day` (December-only,
  F11) and `.test_a_run_of_days_counts_as_a_run_of_days`; `TestLeaveRules` ×6; `TestTimeoff.test_03/test_05`;
  `TestPortalHttp.test_p4_the_page`; `TestStarters.test_r2_nothing_on_install`; `TestInboxFacade.test_u10_…`;
  `TestSeed.test_u12_running_the_seed_again_creates_nothing_new`; `TestApprovalStaticContract.test_the_look_invents_no_colour…`;
  `TestVietnameseIsComplete.test_u13_…`; `TestMyTeamPages.test_mt6_pages_for_a_manager` / `test_mt6b_not_a_manager`.
* **Fail only in the baseline (4), layout only (LS-G10):** `TestApprovalStaticContract.test_u01_every_icon_exists…`,
  `…test_u01_the_area_icons…`, `TestP7Vietnamese.test_z06c…`, `TestPolicyStatic.test_22_policy_assets` — they read sibling
  modules, which the extracted "before" copy does not have beside it. Pass on the worktree.
* **Fail only after (2), layout only (LS-G10):** `TestP7Vietnamese.test_z06d_every_p7_block_is_filled_in` and
  `test_z06e_no_p7_translation_loses_a_placeholder`. Their messages name only `pb_comp_ben`, `pb_formula_studio`, `pb_group`
  and `pb_lifecycle` catalogues — modules this phase does not touch (`git diff` empty). In the baseline they could not find those
  siblings (z06c failed there for the same reason), so they passed vacuously. Pre-existing on origin/19.1, not a regression.

Deliberately changed: `TestLeaveApproval.test_q05f_an_approver_who_may_not_record_leave_is_told_by_name` is **renamed and
rewritten** as `test_q05f_the_routes_last_approver_records_the_leave` — section E changes exactly that behaviour (LS1: the route's
last approver without time-off rights now records the leave; before it stuck at "approved but not recorded"). Passes.
`pb_me_team/tests/test_p8_stuck_leave.py` holds unchanged (the portal supervisor case is a subset of the new condition).

## 2. Upgrade proof (H2, local) and clone proof (H4, server)

**H2 — upgrade only, local, fresh copy `ls_p1_up` of `sf_t2_base`** (`-u` the five modules, no tests): exit 0, **0 ERROR /
CRITICAL lines**, migration log "approval paths ready for 2 compan(ies); none adopted".

| check | company 1 | company 542 |
|---|---|---|
| ready-made paths | 4 | 4 |
| leave kinds it can see / main rows | 74 / 74 | 73 / 73 |

Totals: managed workflows **0**, `lp:` bindings **0**, adopted companies **0**, duplicate main rows 0, main rows whose ready-made
path disagrees with `leave_validation_type` 0, exception rows 0, own paths 0. (`pb_lp_adopted` reads NULL on existing rows — a new
Boolean column is not back-filled — which is False everywhere.)

**H4 — server clone** (`ops/claude_clone.sh up biz_approval_workflow,pb_approval_config,pb_timeoff,pb_leave_setup,pb_me_team`
at `92b8e709f`, copy of p0clone, 276 custom modules staged): upgrade unit exit 0, **0 ERROR / CRITICAL lines** in
`upgrade.log`, versions 19.0.1.12.0 / 19.0.1.15.0 / 19.0.1.24.0 / 19.0.1.4.0, the clone answered HTTP 200. Same SQL: company 1 —
4 ready-made paths, 73 kinds / 73 main rows; managed workflows 0, `lp:` bindings 0, adopted 0, mismatches 0. With vi_VN and id_ID
installed there, the ready-made names were stored in all three languages ("Chỉ quản lý duyệt", "Hanya atasan", …), so the
translation files load on the real server (AM146). An adoption **dry run in `odoo-bin shell`, rolled back**: p0clone's route is
default-equivalent (`_lp_legacy_is_default()` True); `_lp_adopt()` made three routes "Time off · Manager only / Manager, then HR /
HR only", one version each, three `lp:` bindings, nothing for "No approval"; after the rollback 0 managed routes. Clone dropped
afterwards (service inactive, database gone, `/tmp/claude-clone` removed); START/DONE lines are in `/opt/deploy-notes.md`.

## 3. Section E — final text

`pb_timeoff/models/hr_leave_approval.py`:

```python
    def _check_double_validation_rules(self, employees, state):
        # The route's last approver is recording a route the engine already
        # completed (`_pb_records_completed_route`, LS1 — the portal-supervisor
        # seam, generalised). The marker is a module-private object scoped to
        # this one leave: nothing that arrives over RPC can equal it.
        marker = self.env.context.get('_pb_completed_leave_route')
        if (len(self) == 1 and marker == (_PORTAL_ROUTE_APPLIED, self.id)
                and state in ('validate1', 'validate')):
            return
        return super()._check_double_validation_rules(employees, state)

    def _pb_records_completed_route(self, request):
        """LEAVESETUP P1 (LS1) — may THIS person record the route's decision?

        True only when the engine has finished the route: the request is
        approved, it is this leave's, every included approve / joint step is
        done, and the current user is the acting user of an approved seat on
        the LAST of them. Nothing here is a permission to decide anything: the
        decisions were all made, through `engine.decide`, by the people the
        route named. Read under sudo — it is the engine's own bookkeeping, and
        a named person may hold no right to read a step they did not sit on.
        """
        self.ensure_one()
        request = request.sudo()
        if not (request.state == 'approved'
                and request.res_model == 'hr.leave'
                and request.res_id == self.id):
            return False
        steps = request.step_ids.filtered(
            lambda s: s.included and s.kind in ('approve', 'joint')
        ).sorted('sequence')
        if not steps or any(step.status != 'done' for step in steps):
            return False
        last = steps[-1].seat_ids.filtered(
            lambda seat: seat.status == 'approved')
        return self.env.uid in last.acting_user_id.ids

    def _approval_apply(self, request):
        """The last approver approves the leave, as themselves."""
        self.ensure_one()
        if self.state in ('validate', 'refuse', 'cancel'):
            return True
        if self._pb_records_completed_route(request):
            # LEAVESETUP P1 (LS1): the route is complete and this person
            # holds its last approved seat. Recording that is not approving:
            # hr_holidays' own `action_approve` runs elevated, with the
            # module-private marker that lets `_check_double_validation_rules`
            # stand aside for this one leave. `env.uid` stays this person, so
            # the approvers and the chatter carry their name; constraints and
            # the leave-policy checks still run.
            steps = request.sudo().step_ids.filtered(
                lambda s: s.included and s.kind in ('approve', 'joint')
            ).sorted('sequence')
            leave = self.sudo().with_context(**{
                ENGINE_APPLY: True,
                '_pb_completed_leave_route': (_PORTAL_ROUTE_APPLIED, self.id)})
            first_approver = self.env['hr.employee']
            first_user = steps[0].seat_ids.filtered(
                lambda s: s.status == 'approved').acting_user_id
            if len(first_user) == 1:
                first_approver = self.env['hr.employee'].sudo().search([
                    ('company_id', '=', self.sudo().company_id.id),
                    ('user_id', '=', first_user.id)], limit=1)
            try:
                if leave.state == 'confirm':
                    leave.action_approve(check_state=False)
                if leave.state == 'validate1':
                    leave.action_approve(check_state=True)
                    if first_approver:
                        leave.first_approver_id = first_approver
            except (UserError, AccessError) as exc:
                raise UserError(_(
                    "This time off is approved, but it could not be recorded: "
                    "%(why)s Fix that and try again, or ask somebody who looks "
                    "after time off.",
                    why=(exc.args and exc.args[0]) or ''))
            return True
        # WHO MAY RECORD TIME OFF IS THE TIME-OFF MODULE'S OWN QUESTION, and
        # it has a better answer than any group check written here: the
        # officer tier, AND the person the employee's record names as their
        # leave manager, who usually holds no officer group at all. Asking it
        # by trying is the only way to get that answer; what this adds is the
        # sentence the person reads when it says no, because "You cannot
        # approve this leave" on a screen they never opened is not one.
        leave = self.with_context(**{ENGINE_APPLY: True})
        try:
            if leave.state == 'confirm':
                leave.action_approve(check_state=False)
            if leave.state == 'validate1':
                leave.action_approve(check_state=True)
        except (UserError, AccessError) as exc:
            raise UserError(_(
                "This time off is approved, but %(who)s is not allowed to "
                "record it (%(why)s). Ask somebody who looks after approvals "
                "to move this step to a person who is, or give them the Time "
                "off role.",
                who=self.env.user.name,
                why=(exc.args and exc.args[0]) or ''))
        return True
```

**What stock writes under the seam.** `leave.sudo()` lifts the access checks but keeps `env.uid` = the approver, so
`hr_holidays.action_approve` / `_action_validate` write `first_approver_id` / `second_approver_id` from
`self.env.user.employee_id` (the approver's employee in this company, or empty for a person with none) and the `state` tracking
message is authored by `self.env.user.partner_id` — the approver. Test 18 asserts the tracking author is the approving manager, so
no extra note is posted. `_check_approval_update` returns early for the superuser; `_check_double_validation_rules` stands aside
only for the module-private marker on that one leave; Python constraints and the leave-policy write (`rize_policy`
`_pb_validate_policy`) still run — test 33 proves a policy refusal still refuses and is reported as "approved, but it could not be
recorded: Record the manager email…" (never "not allowed"). The portal-supervisor branch is gone: its condition was a strict
subset of the new one (portal + supervisor company + the same request/step/seat checks).

## 4. Live server, read only (H3)

Every query ran with `PGOPTIONS='-c default_transaction_read_only=on'`; nothing was written, nothing restarted.
All five databases have `pb_leave_setup` 19.0.1.3.5, `pb_group` 19.0.2.6.0, `biz_approval_workflow` 19.0.1.11.0,
`pb_approval_config` 19.0.1.14.1, `pb_timeoff` 19.0.1.23.0, `pb_me_team` 19.0.1.2.4 installed (dependency check for §C).
"Kinds" = active `hr.leave.type` the company can see (own + shared), per `leave_validation_type` (hr / manager / both / no_validation).
Default-equivalent = what `_lp_legacy_is_default()` answers (bound published unmanaged route = exactly the two seeded steps).

| DB | company | active leave binding(s) | published route of that binding | default-equivalent | kinds hr/mgr/both/none | `hr_lead` holder | `payroll_mgr` holder |
|---|---|---|---|---|---|---|---|
| payobook | 1 Your Company | `''`/any → wf 2 "Time off" | rev 2: manager if vt∈[manager,both]; hr_lead if vt∈[hr,both] | **yes** | 55/2/4/16 | uid 2 (pool of 1) | uid 2, backup 4430 |
| payobook | 2 Payobook | `''`/any → wf 36 | rev 2: seeded two steps | **yes** | 55/2/4/16 | uid 2 | uid 2, backup 4430 |
| payobook | 5 Payobook Vietnam JSC | `''`/any → wf 11952 "No approval needed" (fast lane) | rev 1: fast (the seeded wf 70 exists but is not bound) | no — set to "No approval needed" | 56/3/4/17 | uid 6678, backup 7 | uid 8, backup 2301 |
| payobook | 6 Payobook Singapore Pte Ltd | `''`/any → wf 104 | rev 2: seeded two steps | **yes** | 55/2/4/16 | uid 2 | uid 2, backup 4430 |
| payobook | 7 SG Company | **none** (leave not on the engine) | — | no — no route (adoption would seed one first) | 55/2/4/16 | none | none |
| payobook_template | 1 My Company | `''`/any → wf 2 | rev 2: seeded two steps | **yes** | 53/2/2/16 | uid 300 | uid 300 |
| p0clone | 1 My Company | `''`/any → wf 2 | rev 2: seeded two steps | **yes** | 53/2/2/16 | uid 300 | uid 300 |
| rize | 1 Rize Farms | `''`/any → wf 2 | **rev 4 (published 11 Dec)**: ONE step "manager if validation_type **eq ''**" | no — customised (and broken, see below) | 47/2/44/15 | uid 653 (pool of 3) | **none** |
| rize | 377 Rize — Employee preview | `''`/any → wf 17523 | rev 1: seeded two steps | **yes** | 47/2/9/15 | uid 2 | uid 2 |
| sudima | 1 Sudima Panels Vietnam | `''`/any → wf 2 | rev 3: review by manager (skip if none) ; any-of team "HR final approval" [uid 2] | no — customised | 53/2/2/16 | uid 300 | uid 300 |

No database has `pb_leave_path` yet (as expected before P1).

### Live findings worth Fable's attention (not touched — read only)
1. **rize company 1 asks nobody since 11 Dec.** Route rev 4 has one step whose condition is `validation_type eq ''` (the builder
   defect FACTS §1.3: an `in` condition edited into `eq` with an empty value). It is never true, so every leave request is
   included in no step → fast lane. Since rev 4: 3 requests (ids 1053–1055) `approved` with **0 decisions**.
2. **Those 3, and 6 earlier ones (rev 3, ids 461, 462, 1043, 1045, 1050, 1051, decided by a person), sit at "approved but not
   recorded"**: the leave-policy check refuses ("Record the manager email and completed leave form evidence before approval.",
   policy `workflow_mode = email_form`), and today's wrapper words it as "<name> is not allowed to record it (…)". This is test
   33's exact scenario: after P1, a COMPLETED route reports it as "approved, but it could not be recorded: <the check>" — the
   policy refusal itself is unchanged (it must be met). The 3 fast-lane ones keep the old wording (no seat → section E's
   condition is false). One request (1046, rev 3) is pending.
3. rize company 1 has **no `payroll_mgr` holder**: an adopted rize with "Ask payroll" or a payroll step would stop on it; the
   "tell payroll" notice (LS7) would reach nobody (by design: no error).
4. payobook company 7 "SG Company" has no leave route at all (stock approval); `_lp_adopt` would lay the seed first.

## 5. Module placement (C) and the dependency check

Models, compiler, adoption and the path-aware adapter are in `pb_leave_setup` as the handover says; generic fixes (E, F1–F5) in
`pb_timeoff`. `pb_leave_setup` now also declares `biz_approval_workflow` and `pb_group`. **No cycle and no new install:** both were
already in `pb_leave_setup`'s dependency closure (through `pb_timeoff` → `biz_approval_workflow`, and `pb_group` through the
existing chain); `pb_group`'s own closure contains neither `pb_leave_setup` nor `pb_timeoff`. On the live server all five
databases have `pb_leave_setup`, `pb_group`, `biz_approval_workflow`, `pb_timeoff` installed (§4). `pb_timeoff` already depended
on the engine. Release order (AM137): `biz_approval_workflow` first (new column `managed_by`).

## 6. Deviations from the handover (each deliberate)

1. **The `lp:` kind and the five `lp_*` facts are sent only for an ADOPTED company** (F6 said: whenever a path is found). Routing is
   identical either way (no `lp:` binding exists for an un-adopted company), but sending them always would put five new yes/no
   facts into every leave request's drawer and an unknown kind on every request on all five databases at release — a visible
   change in a phase that must be dark. P2's "Try an example" can call `_lp_facts` directly.
2. **People & backups (role usage: `_roles_in_use`, `_role_steps`) still reads managed routes.** The handover asked every count
   built from workflows to ignore them; for this one that would hide a real gap (e.g. an adopted company whose path has a payroll
   step and nobody holding `payroll_mgr` — rize company 1 today). Route LISTS, rows, pickers and bulk counts do ignore them.
3. `set_no_approval_bulk` **skips** (with the same sentence) a process whose company has managed bindings, and
   `seed.set_no_approval_needed` leaves managed bindings alone; switching only the Matrix route off would change nothing anybody
   meets for an adopted company. `get_workflow` also refuses a managed route, because opening one starts a draft.
4. C7 also requires both people to be internal logins **of the path's company** ("Choose people who work in this company and can
   sign in."); someone outside it could never hold a seat, so the step would always fall through to the stand-in or stop.
5. "Missing" for a relative step also covers "may not hold an approval seat in the company" (the engine filters the same people
   for an adapter step, `pb_updates` for a manager step), so a portal manager without a seat gives the HR tail, not a stuck request.
6. Compiled step titles are in the company partner's language (`STEP_TITLES` `_lt` constants), so compiling twice gives the same
   route and a Vietnamese company reads Vietnamese titles.
7. Without a record (a preview), an adapter step reads optional `example['slot_uids'] = {slot: [uid]}`, else stops with
   `slot_missing`.
8. `biz.approval.workflow.managed_by` has the label "Set on another screen" (vi + id) rather than the derived "Managed By".
9. `_lp_adopt` on a company with no leave route at all lays the seed first and refuses with a plain sentence if it still has none.
10. `lp_extra_payroll` is also false when the path has its own payroll step (no tail exists then; no behaviour difference).

No FACTS entry turned out wrong.

## 7. New gotchas

Appended to `LEAVESETUP_LEDGER.md` as LS-G6 … LS-G12 (export trap, unique index before constraints, `_lt` for compiled titles,
batch writes of steps, sibling-reading static tests under G55, the live rize route, the shared clone name).

## 8. What P2 needs (path API)

All private (underscore) — call them from P2's own facade after its own access gate.

* `res.company._lp_ensure_company()` — idempotent seeding (four ready-made paths + a main row per visible kind).
* `res.company._lp_adopt()` / `._lp_unadopt()` — switch a company's leave onto / off its paths (idempotent).
* `res.company._lp_legacy_is_default() -> bool` — the P2 auto-adoption test (LS3); `._lp_legacy_workflow()` — the company's own
  bound leave route; `._lp_engine_managed() -> bool`.
* `pb.leave.path.use.effective_path(leave_type, company, division=None) -> pb.leave.path` (public, `@api.model`).
* `pb.leave.path._lp_definition() -> dict | None`, `._lp_publish() -> int` (versions published), `._lp_bind()`,
  `._lp_unbind(archive_route=False)`, `._lp_sync()` (publish + bind when the company is adopted; called by create/write/step
  changes automatically), `._lp_signature()`, `pb.leave.path._lp_ensure_ready(company) -> {ready_key: path}`.
* `hr.leave._lp_effective_path(company=None, division=None)`, `._lp_facts(path, company=None) -> {fact: {'value','unit'}}`,
  `._lp_step_status(path, company=None) -> {step_id: 'ok'|'missing'|'duplicate'}`, `._approval_slot_uids(slot)`,
  `._approval_slot_missing_reason(slot)`.
* Writing a kind's main path = writing `pb.leave.path.use.path_id` (mirror to `leave_validation_type` and LS5 are automatic);
  writing a path's steps through `step_ids` commands is checked once at the end. Ready-made paths refuse any change.
* Words already translated for P2: the four ready-made names, the six step kinds, every constraint sentence (vi + id).
* Live facts for P2's adoption (§4): default-equivalent = payobook co 1, 2, 6; payobook_template; p0clone; rize co 377.
  Not default-equivalent: payobook co 5 ("No approval needed"), payobook co 7 (no route), rize co 1 (broken rev 4), sudima
  (customised review + team).
