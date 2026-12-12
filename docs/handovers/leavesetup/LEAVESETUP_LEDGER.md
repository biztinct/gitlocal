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
