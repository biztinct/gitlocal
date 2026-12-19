# LEAVESETUP — close-out (Opus, 12 Dec 2026)

Programme: one page for everything about leave, and one place that decides who approves it.
Design `LEAVESETUP_DESIGN.md` · facts `LEAVESETUP_FACTS.md` · ledger `LEAVESETUP_LEDGER.md` (LS1–LS9, LS-G1…G27) ·
reports `LEAVESETUP_P1_REPORT.md`, `LEAVESETUP_P2_REPORT.md`, `LEAVESETUP_P3_REPORT.md`.

## 1. What the programme changed, in one page

**Before.** Who approves leave was decided in two places that could disagree: the kind's "Who approves it" and the
"Time off" route under Settings › Approvals, which read the kind through a hidden condition the route screen showed
wrongly and could break (one tenant company was approving every request at once because of it). Leave settings lived in
four places (the kinds list, the Kinds of leave screen, Approvals, Holidays), the Settings "is set up" card's links did
nothing, and a second, poorer copy of the kinds list sat in Settings.

**After.**
- **One page, Leave set-up** (Workforce › Settings, ⌘K "Leave set-up" / "Who approves leave", the old Kinds of leave
  address): Kinds of leave · Who approves · Allowance and pay · Holidays · Check and finish, on the shared guided shell.
  Inside Workforce › Settings the step "How is leave set up?" shows the same page in place.
- **Approval paths** (P1): four ready-made (Manager only / Manager, then HR / HR only / No approval) plus the company's
  own; an own path can name a person (with a required stand-in) and can be for one part of the business, on top of the
  kind's main path. Each path runs on the existing approval engine as its own route (`managed_by='leave_path'`,
  `kind_key='lp:<id>'`); the leave adapter works out the effective path of each request. No second engine.
- **Recording** (LS1): once the route has completed a request, the last approver's decision is recorded even when that
  person holds no time-off rights (payroll, a named person). Nobody is let onto a decision they do not hold.
- **Generic fixes felt everywhere**: no accidental fast lane (a path always asks somebody unless it is "No approval"),
  unpaid read from the kind's own pay answer, the pay-month check counts only this company's non-cancelled runs,
  "No approval" leave still tells payroll when that month is being worked out (LS7).
- **Approvals page**: the Time off row is a summary with "Open Leave set-up" for a company on paths; its route is no
  longer edited there. `in [...]` conditions are read-only in the builder (the defect that broke the route).
- **Settings** (P3): the old kinds table is gone (its days / pay / who-pays editing moved into step 3), the "is set up"
  card's links open their step, the card sits at the top beside THIS AREA.
- **Learn** (P3): lessons "Set up leave" and "Who approves leave", three helper answers, the Approvals answer points
  leave to Leave set-up.

## 2. The state of each live company

Read on the live server (read-only, 12 Dec 2026 after the P2 release; P3 not released). "On paths" = `pb_lp_adopted`
and three active `lp:` bindings. Company ids, not names, for the tenants.

| Database | Company | Before (P1 report §4) | Now |
|---|---|---|---|
| payobook | 1 | seeded route | **on paths** |
| payobook | 2 | seeded route | **on paths** |
| payobook | 5 (Vietnam company) | "No approval needed" route (fast lane) | on its route — press "Use approval paths" after a look |
| payobook | 6 (Singapore company) | seeded route | **on paths** |
| payobook | 7 | no leave route (stock approval) | on stock approval — pressing "Use approval paths" lays the route first |
| payobook_template | 1 | seeded route | **on paths** |
| p0clone | 1 | seeded route | **on paths** |
| tenant A | 1 (main company) | customised route, broken (one step that is never true: every request approved at once) | on its route — **the most important one to switch** (see §4) |
| tenant A | 377 (employee preview) | seeded route | **on its route** — P2 expected it to be adopted; it was left (its route no longer equals the seed, or the step failed; the release log has the reason) |
| tenant B | 1 | customised route (review by manager, then an HR team) | on its route — switch only after the owner agrees the paths say the same |

A company made from now on (P3, C2) starts on its paths when its seeded route is laid (never blocks the company).

## 3. The rollback door

`pb.leave.setup.unadopt()` (Time off administrator or settings administrator; no button, by design), per company, for
`self.env.company`: ends that company's `lp:` bindings (kept as history, `active=False`) and clears `pb_lp_adopted`.
What it restores: requests go back to the company's own leave route (the binding `''`/`any`, never touched by adoption)
as before switching; `leave_validation_type` on every kind mirrors its main path, so the old route reads the same
answers for the ready-made paths — a kind on an own path reads "HR team" there (the mirror's `hr`), and exceptions for
parts of the business are not followed by the old route. What it does NOT undo: own paths, exceptions and the path rows stay (inert); requests already
decided keep their history; a request waiting on a path route finishes on that route. Switching back on is "Use
approval paths" again (idempotent). Shell: `env['res.company'].browse(<id>)._lp_unadopt()`.

## 4. Open items

1. **Companies still to press "Use approval paths"**: payobook 5 and 7, tenant A 1 and 377, tenant B 1. Tenant A 1 asks
   nobody today (LS-G11); switching it puts its kinds on their mirrored paths at once. Tenant A has **no payroll team
   holder** — a path with a payroll step, or "Ask payroll", would wait on nobody there.
2. **The empty payroll seat** (tenant A) and any "team nobody is in" now show in Check and finish with "Choose who".
3. **LS-G17 — "First approval" on an own path stays empty** when the last approver has no employee record in the company
   (a payroll login, a named person): stock records only the last approver for a single-validation kind. The full trail
   is on the approval request and in the leave's messages. Left as is (P3 ruling C3); changing it means touching the
   recording seam.
4. Holidays are judged per calendar year: in late December a company that has loaded next year's holidays but none for
   this year shows "no holidays this year" until 1 January.
5. Indonesian on the Settings page: `pb_settings` has no Indonesian catalogue at all (LS-G24).

## 5. Where each piece lives

| Piece | Where |
|---|---|
| Path models, mirror, compiler/publisher, adoption, new-company seeding | `pb_leave_setup/models/leave_path.py` (P1), `leave_set_up.py` `ResCompanyLeaveSetUp` (P2 auto-adopt, P3 C2) |
| Effective path, `lp_*` facts, named-person slots | `pb_leave_setup/models/leave_path_adapter.py` |
| Recording seam (LS1), adapter bridge | `pb_timeoff/models/hr_leave_approval.py` |
| Engine `adapter` mode, `managed_by` | `biz_approval_workflow/models/definition.py`, `engine.py`, `workflow.py` |
| Leave set-up server half (`get_set_up`, writes, checks, example, adoption, C1 confirm) | `pb_leave_setup/models/leave_set_up.py` |
| The page | `pb_leave_setup/static/src/js/leave_set_up.js` (+ `_board.js` step 2, `_allowance.js` step 3), `xml/leave_set_up.xml`, `scss/leave_set_up.scss` |
| Kinds of leave (step 1, embedded) | `pb_leave_setup/static/src/js/leave_setup.js`, `xml/leave_setup.xml` |
| Approvals page Time off row | `pb_approval_config/models/matrix_facade.py`, its builder |
| Settings step + "is set up" card | `pb_settings/static/src/js/settings_inplace.js` (`INPLACE`, `BUILDERS.leave_set_up`), `settings_studio.js`/`.xml` |
| Holiday calendar per country door | `pb_timeoff/static/src/js/pb_timeoff.js` (`tab_holidays:<code>`) |
| Lessons and answers | `docs/tutorial_poc/author/data.js` → `pb_learn/static/content/learn_content.json`, `pb_learn/static/src/anchors.json` |
| Tests | `pb_leave_setup/tests/test_leavesetup_p1/p2/p3.py`, `pb_approval_config/tests/test_leavesetup_managed.py`, `pb_settings/tests/test_leavesetup_p3.py`, `pb_learn/tests/test_leavesetup_lessons.py` |
