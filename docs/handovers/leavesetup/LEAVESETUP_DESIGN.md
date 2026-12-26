# LEAVESETUP — design (Fable, 12 Dec 2026)

Mock-up (owner-approved 12 Dec 2026): `docs/design/leave-setup-poc.html`. Facts: `LEAVESETUP_FACTS.md`. Gotchas: `LEAVESETUP_LEDGER.md`.

## 1. The problem

Who approves leave is decided in two places that can disagree: the kind's "Who approves it" and the Time off route under Settings › Approvals,
which only honours the kind through a hidden condition the route screen misdescribes and can break (FACTS §1). On top: no link between the two,
dead links on the "Workforce is set up" card, a duplicate old kinds table, and leave settings spread over four areas.

## 2. Owner rulings (binding)

- R1. One page, **Leave set-up** (Workforce › Settings), five steps: Kinds of leave · Who approves · Allowance and pay · Holidays · Check and finish.
- R2. **Approval paths**: four ready-made (Manager only / Manager, then HR / HR only / No approval) **plus the customer's own paths**.
- R3. An own path may contain a **named person**, with a **required stand-in** — asked when the person is on leave, has left, or is the one asking.
- R4. An own path may be **for one part of the business**. It sits on top of the kind's main whole-company path for those people only; it never replaces it.
- R5. "No approval" leave still **tells payroll** (told, not asked) when that month's pay is already being worked out.
- R6. The approval matrix stays for every other process. Its Time off row becomes a summary card with "Open Leave set-up"; Time off is no longer edited there.
- R7. Ignore the Codex approval-matrix mock-up (`docs/design/approval-matrix-poc*`, `leave-settings-review.html`); it is not being built.
- R8. White-label: the word "Odoo" never appears in anything a user can see. Plain words on screen (GUIDED_STUDIO_STANDARD, concise forms).

## 3. Architecture

**One engine.** A path runs on the existing approval engine. There is no second approval mechanism.

**A path = one managed workflow.** Each non-"none" path of a company compiles to its own `biz.approval.workflow` (`managed_by='leave_path'`), published by code,
bound at company scope with `kind_key = 'lp:<path id>'`. The leave adapter works out the *effective* path of a request
(kind's main path, or the exception for the employee's division) and sends that as `kind_key`. The engine already prefers an exact kind over `'any'` (FACTS §3),
so: adopted company → the path's route; not adopted → no exact binding → the legacy "Time off" route (`'any'`) exactly as today.

**Why not one route with conditions** — one condition per step; the legacy design is precisely what the builder corrupts.
**Why not scoped bindings for parts of the business** — scope outranks kind in the engine, so a division binding would capture every kind. The adapter resolves the exception instead.

**Data (module placement is in the P1 handover):**
- `pb.leave.path` — per company; `ready_key` (manager|both|hr|none) for the four ready-made, else an own path; optional `division_id` (own paths only); ordered `step_ids`; `workflow_id`.
- `pb.leave.path.step` — `kind` manager | manager2 | head | hr | payroll | person; `user_id` + `standin_user_id` for person.
- `pb.leave.path.use` — (company, leave type, division|False) → path. The row with no division is the kind's **main** path; rows with a division are exceptions.
- `res.company`: `pb_lp_adopted`, `pb_lp_long_on`, `pb_lp_long_days`, `pb_lp_unpaid_on`, `pb_lp_payrun_on`.

**`leave_validation_type` becomes a mirror**, kept for stock and for un-adopted companies: none → `no_validation`; manager/both/hr → the same; own path → `hr`.
It is two-way for the ready-made four, so the old drawer keeps working until P2 replaces it.

**Compiled route of a path** (steps in order, then the tail):

| Path step | Engine step | Condition |
|---|---|---|
| manager | `who.mode='manager'` | `lp_has_manager eq True` |
| manager2 | `who.mode='skip'` | `lp_has_manager2 eq True` |
| head | `who.mode='adapter', slot='head'` | `lp_has_head eq True` |
| hr | role `hr_lead`, company | none |
| payroll | role `payroll_mgr`, company | none |
| person | `who.mode='adapter', slot='person:<step id>'` | none |
| tail, if the path has no hr step | role `hr_lead` | `lp_extra_hr eq True` |
| tail, if the path has no payroll step | role `payroll_mgr` | `lp_extra_payroll eq True` |

The `lp_*` facts are worked out by the adapter per request, knowing the effective path:
- `lp_has_*` — that person exists, is active, is not the asker/maker, and is not a repeat of an earlier step of the same path (a repeat is "duplicate", not "missing").
- `lp_extra_hr` — the path has no hr step AND (a relative step is *missing* OR long-leave switch on and days > N OR unpaid switch on and the kind is unpaid).
- `lp_extra_payroll` — the payroll switch is on AND the leave falls in a month whose pay is being worked out.
So thresholds and switches change behaviour without republishing, and **at least one approve step is always included** (no accidental fast lane).

**Two small engine extensions** (generic, not leave-specific):
1. who mode `adapter` — the record's own model resolves the approver (`_approval_slot_uids(slot)`); used for department head and named person + stand-in.
2. `biz.approval.workflow.managed_by` — a managed workflow is hidden from the Matrix lists and cannot be edited there.

**Recording the decision (security seam, LS1).** Today the last approver must personally hold hr_holidays rights or the leave sticks at "approved but not recorded".
With own paths the last approver may be payroll or a named person. The route is the authority: once the engine has completed the request and the current user holds an
approved seat on the last approve step, the leave is recorded with elevated rights — the existing portal-supervisor seam, generalised. Everything else is unchanged.

**Adoption.** A company is *adopted* when its path bindings exist. P1 ships dark (nobody adopted). P2 adopts companies whose published legacy route is equivalent to the seeded default
(behaviour-neutral apart from the intended fixes); a customised route is never overwritten silently — it is listed in "Check and finish" with a preview.

## 4. Phases

| Phase | Scope | Live effect |
|---|---|---|
| **P1** server foundation | engine `adapter` mode + `managed_by`; path models, mirror, compiler/publisher, adoption API; adapter (effective path, facts, slots, recording seam, blocked-bypass guard, unpaid + pay-month fixes, tell payroll); Matrix hides managed workflows | Dark. Only the generic fixes are felt. |
| **P2** the page, steps 1–2 | Leave set-up page on `pb_guided_studio`: Kinds list with path on the row, kind drawer, Who approves board, own-path editor (named person, part of the business), extra checks, Try an example; adoption of default-equivalent companies; Time off summary card in the Matrix | The new page is the way to set leave approvals. |
| **P3** the rest | steps 3–5 (policies, holidays, Check and finish with one-press fixes); old kinds table removed; "is set up" links + spacing fixed; ⌘K; Learn lessons; vi/id sweep; close-out | Programme complete. |

Each phase: handover `LEAVESETUP_P<n>_HANDOVER.md` → Opus builds, tests, self-reviews → `LEAVESETUP_P<n>_REPORT.md`.
