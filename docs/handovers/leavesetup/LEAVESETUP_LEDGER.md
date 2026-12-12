# LEAVESETUP — rulings and gotcha ledger

Add a row whenever a gotcha is hit. Every handover in this programme references this file.

## Rulings

- **LS1 — recording is not approving.** TIMEOFF2 R10 / AM97 say "never sudo an approval". That stands: nobody is ever let onto a decision they do not hold.
  What changes: once the ENGINE has completed a leave request and the current user holds an approved seat on its last approve step, writing the leave's state
  is a mechanical recording and runs elevated (the portal-supervisor seam at `pb_timeoff/models/hr_leave_approval.py:418-438`, generalised). The sentinel stays module-private.
  Python constraints and the leave-policy checks still run. Any other caller keeps today's behaviour.
- **LS2 — one editor.** After P2 nothing but Leave set-up writes who approves leave. `leave_validation_type` is a mirror (DESIGN §3), never a second source.
- **LS3 — never overwrite a customised Time off route silently.** Adoption is automatic only for a route equivalent to the seeded default.
- **LS4 — a path for a part of the business is an exception on top of the main path**, never a replacement; a kind always has a main whole-company path per company.
- **LS5 — "No approval" is type-wide.** Stock validates a `no_validation` type at create for every company, so for a kind shared by several companies
  "No approval" applies to all of them or none.
- **LS6 — part of the business = `pb.division`** for leave (the only scope a leave request carries; FACTS §3).
- **LS7 — tell payroll is always on** for "No approval" leave that falls in a pay month being worked out (a notice, never a step). "Ask payroll" is the switch `pb_lp_payrun_on`.
- **LS8 — the extra-check switches default OFF** on every existing company (no behaviour change at release).
- **LS9 — nothing is created or edited by hand on rize or sudima** (LEAVEPOLICY R10); migrations and screens only. Demo records are prefixed DEMO, never a tenant name.

## Gotchas

- LS-G1. The main checkout `/Users/adity/Documents/GitHub/gitlocal` is ~480 commits behind origin/19.1; `~/odoo19/odoo-local.conf` points at it. Always pass `--addons-path` with the worktree.
- LS-G2. `notify` steps ignore their condition and fire at submit (engine:1281-1302) — never use one for a conditional "tell".
- LS-G3. `seed.lay` takes the first workflow of (company, process) and ignores `kind_key`; with several leave workflows per company never call it to find "the" leave route — filter `managed_by = False`.
- LS-G4. `hr.payslip.run` has no `company_id`.
- LS-G5. `hr.leave.type` may be shared by companies (`company_id` empty) while paths, bindings and responsibilities are per company.
- LS-G6 (P1). A "before" `.pot` exported with `odoo-bin i18n export` from a database whose `--addons-path` puts a `git archive`
  copy of the old modules first still listed the NEW python code terms of `pb_timeoff`/`biz_approval_workflow`. Do not diff two
  exports to find a phase's new words: diff the AFTER export against the module's own `vi_VN.po`, limited to the phase's words.
  (`--addons-path` must come BEFORE the `i18n` sub-command.)
- LS-G7 (P1). A `models.UniqueIndex` fires at INSERT, before any `@api.constrains`: the caller gets a psycopg2 `UniqueViolation`,
  not the plain `ValidationError`. `pb.leave.path.use` checks "one row per (company, kind, part)" in `create`/`write` first.
- LS-G8 (P1). `self.env._(variable)` is never extracted, and a Selection label is a MODEL term, not a python one: a title compiled
  in the company's language must be an `_lt(...)` constant (exported with `#. odoo-python`), or the python lookup finds nothing.
- LS-G9 (P1). Steps written through the path (`step_ids` commands) reach the step's own create/unlink one line at a time; a
  shape check there sees half-written paths. The path writes them under a module-private batch marker and checks once at the end.
- LS-G10 (P1). With G55's extracted "before" modules, sibling-reading static tests change outcome by layout only:
  `TestApprovalStaticContract` (icons, area icons), `TestPolicyStatic.test_22_policy_assets`, `TestP7Vietnamese.test_z06c` fail
  BEFORE and pass after; `test_z06d`/`test_z06e` pass before (vacuously) and fail on the worktree for pb_comp_ben / pb_lifecycle /
  pb_formula_studio / pb_group catalogues this programme never touched. Judge those by name, not as regressions.
- LS-G11 (P1, live, read only). rize company 1 published its leave route rev 4 on 11 Dec 2026 with ONE step "their manager when
  validation_type eq ''" (FACTS §1.3 builder defect). It never holds, so every request takes the fast lane: requests 1053–1055 are
  "approved" with no decision, then stuck on the leave-policy evidence check. Not adoptable as default-equivalent (LS3).
- LS-G12 (P1). `ops/claude_clone.sh` uses ONE fixed name (`claude_clone`, port 8099) for every Claude session; another session
  (OPENROLE) used and dropped it minutes before this phase. Read the tail of `/opt/deploy-notes.md` before `up`, and `drop` after.
- LS-G13 (P1 review, Fable). The ten deviations in `LEAVESETUP_P1_REPORT.md` §6 are accepted as built. Notably: the `lp:` kind and the `lp_*` facts
  are sent only for an ADOPTED company, and People & backups still counts seats that managed routes need.
