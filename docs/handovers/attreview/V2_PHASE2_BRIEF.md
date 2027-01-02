# ATTREVIEW-V2 Phase 2 — "On leave" from the Attendance review drawer

Worktree: `/Users/adity/Documents/GitHub/gitlocal-attreview2` (branch `attreview-v2`, at `origin/19.1`, which already
contains Phase 1: read `docs/handovers/attreview/V2_PHASE1_BRIEF.md` and `V2_PHASE1_REPORT.md` first).
**Do not commit, push, deploy, ssh to any server, or start other agents.**

## 1. Goal

In the review drawer of `/my/team/attendance`, a manager can answer "What happened on this day?" with
**Worked** (today's behaviour, unchanged) or **On leave**. "On leave" creates a normal leave request for that
employee, which goes through the usual leave approval. Mock-up reference (the "On leave" panel only):
`docs/handovers/attreview/attendance-review-v2-poc.html`. "Day off" and "Absent" are NOT built.

## 2. Owner decisions (final — do not reopen)
- D1. "On leave" **sends a leave request** to approval; it never records approved leave directly (unless the leave
  type itself needs no approval).
- D2. **Past days are allowed** from this screen for any leave type the employee can use, even though the normal rule
  restricts past-dated leave to HR. The request is flagged as entered late and HR gets the usual alert (the same
  `pb_backdated` / `_pb_alert_hr` handling the self-service path uses at `pb_ess_workforce/models/ess_workforce.py:~898`).
- D3. When a **team manager** (portal supervisor) marks the day as leave, that **counts as the manager's own approval
  step** and the request goes on to the next approver (HR lead). It must not end up "nobody can approve it".
  Attendance managers: the request simply goes to the usual approver chain.
- D4. No attendance-allowance, Day off or Absent.

## 3. Verified facts (do not work these out again)

Leave creation today
- Self-service: `pb.ess.workforce.apply_leave` (`pb_ess_workforce/models/ess_workforce.py:856`): `_require_own_employee`
  → `_leave_vals` (:681; uses `pb.timeoff._pb_dates`, `_pb_request_vals` at `pb_timeoff/models/timeoff_request.py:98`)
  → `_leave_guard('apply')` (:753) → `Leave.sudo().create(vals)` + `action_confirm()` in one savepoint. It forces the
  session's own employee. Half-day = `request_date_from_period`/`request_date_to_period`; unit from the type's
  `request_unit`.
- On behalf: `pb.timeoff.apply_on_behalf` (`pb_timeoff/models/pb_timeoff.py:819`) — officers only (`_require_officer` :59),
  no sudo. A portal team manager and a bare attendance manager cannot use it.
- Approval: `hr.leave` uses `biz.approval.adapter.mixin` (`pb_timeoff/models/hr_leave_approval.py:89`); `create()` (:583)
  calls `biz.approval.engine.submit(leave)` when in `confirm` and engine-managed; default route "Their manager" then
  "HR lead" (:823); `no_validation` types are approved at create. `submitter_uid = env.uid`, makers =
  `{create_uid, employee.user_id}` (:207-233). Manager step = `leave_manager_id or parent_id.user_id` (:290).
- Independence: the default route has `independent=True` (`chain_shim.py:128`); `_conflict_swap`
  (`biz_approval_workflow/.../engine.py:740`) swaps in a backup when the approver is a maker; without one the request is
  blocked (:785). Engine request/step/seat/decision/event lines are READ-ONLY to code outside the engine (release
  note APPROVAL-LOCK, 18 Dec 2026): every change must go through the engine's own API.
- Backdating: `_pb_backdate_verdict` (`pb_timeoff/models/leave_rules.py:173`); under `sudo()` create sees an officer.
- Types for an employee: `pb.ess.workforce._my_appliable_types(emp)` (:630; `pb_leave_setup/models/ess_workforce.py:27`
  drops `pb_ls_hr_only` types). Balances: `pb.timeoff._pb_ledger_numbers([emp], type_ids)`
  (`pb_timeoff/models/timeoff_tabs.py:303`) → given/taken/booked/waiting/left (`left` None when no allocation).
  Dry run: `_pb_predict_create` (`timeoff_request.py:673`) creates and rolls back in a savepoint and reports
  `blocked`, `block_reason`, `approver_label`.
- Errors that can surface at create: overlap ("An employee already booked time off which overlaps…", contains
  `\n\t`), no allocation / not enough balance, approver missing ("waiting for an approver to be set").

Attendance side
- `_pb_excused_dates(points=None)` (`pb_attendance_policy/models/day_evidence.py:53`) → `{roster_id: 'leave'|'before'}`;
  a leave counts only when `state == 'validate'`, `request_unit_half` and `request_unit_hours` are False, the roster row
  has a policy, no `pb_attendance_id`, no corrected in/out, and there are no punches on the day.
  **Trap:** `request_unit_half` is computed from the leave TYPE's unit, so a full-day request on a half-day or hourly
  type never excuses the day.
- `sheet.py:91` computes excused; `sheet.py:136` drops excused rows. `review.py:131-133` skips excused rows in `_flags`
  only when the row has no history entry. A leave in `confirm` changes nothing today: the row stays flagged.
- `clock_payroll.py:236` already counts confirm/validate1/validate leave as payroll evidence.
- `pb_me_attendance_review` depends only on `pb_me_team`, `pb_attendance_policy`, `pb_import_kit`.
- Scope gate: `pb.team.day.review._scope()` (`review.py:46`) and `_one()` via `_domain(team)`. Portal supervisors:
  `_portal_supervisor_companies()` (`biz_approval_workflow/models/portal_supervisor.py:20`), team = direct reports.
- Tests to copy: `pb_ess_workforce/tests/test_wdgap_qf3.py` (`EssWorkforceCase` in `tests/common.py`,
  `_approval_seed_default(cls.company)`), `pb_timeoff/tests/test_timeoff.py::test_04_apply_on_behalf`, and this module's
  `tests/test_review.py` (its setUp clears `leave_manager_id`; see the comment there).

## 4. What to build

### 4.1 When "On leave" is offered
Only for a flagged day (`check`) that has **no clock records at all** (and no pending correction, not locked/closed),
for a manager in scope. Full day only (no half day, no hours) in this phase. If the day has any clock record, the
choice is not shown at all (no disabled control). Not offered on ready / confirmed / waiting days.

### 4.2 Drawer
- When 4.1 holds, the drawer starts with step 1 "What happened on this day?" — two large choice cards: **Worked**
  ("Add the clock times") and **On leave** ("Send a leave request"). Nothing preselected. Choosing Worked shows
  exactly today's drawer body. Choosing On leave shows the leave panel and hides the times/rules sections.
- Leave panel: the leave kinds this employee can use, as cards with the days left where the kind has a balance
  (`left`), and a plain note where it has none; kinds with days left first. Below: one sentence, e.g. "1 day of
  Annual leave on Thu 17 Dec 2026. 6.5 days left after this." and who it goes to (the `approver_label` from a dry run),
  e.g. "This goes to <name> for approval." For a team manager (D3): "Your choice counts as your approval. It then
  goes to <next approver>." An optional note box. Primary button "Send leave request"; hint text says what is missing.
- Problems are shown in plain words before sending where the dry run can know them (no days left for that kind → the
  card is shown but marked "No days left" and cannot be sent; overlap with existing leave → "<Name> already has leave
  on this day." with nothing to send; no approver → say so and tell them to ask whoever looks after approvals).
  Rewrite any raw system message (e.g. the overlap text with tabs/new lines) into one plain sentence; never show raw
  multi-line system errors.
- After sending: toast "<name> · leave request sent", the drawer moves to the next review day (same as a correction).

### 4.3 While the request waits; after a decision
- The board row and the review record show state **Waiting** with pill "Leave request sent" (VI twin) and, in the
  drawer/summary, the kind, who it waits for, and a "View request" link if the existing approvals page link pattern
  used for corrections ("View approval") applies. No second leave request can be sent for that day.
- Approved → the day is excused and leaves the lists (existing behaviour) — make sure this also holds for a day that
  already has review history (see `review.py:131-133`): an approved-leave day must not keep showing in To review.
- Refused / cancelled / sent back → the day returns to needs review automatically, and the drawer history shows one
  line "Leave request refused" (or similar) so the manager knows why it is back.
- Add the pending-leave state to the row `version`/signature and the drawer `version` so open screens notice.

### 4.4 Server
- New op `leave_options {id}` → kinds with `left`, default suggestion, dry-run result per chosen kind if cheap (or a
  second op `leave_preview {id, type}`), and `leave {id, version, type, note}` → creates the request. Both gated by
  `_scope()` + `_one()` (the roster row must be in the caller's scope) + 4.1 conditions re-checked server-side.
- Create it the sanctioned way: reuse the existing request-building helpers (`_pb_request_vals`, guards, backdate
  flag + HR alert per D2) for the ROW's employee and date, then `sudo().create` after the gate, like the self-service
  path. The reason text must say who asked, e.g. "Marked as leave by <manager name> from Attendance review. <note>".
  Do not copy large blocks of leave logic; call the existing methods. If a helper insists on "own employee", add a
  small, clearly named internal entry point in the owning module rather than bypassing its checks, and say so.
- Dependencies: add what is truly needed to the manifest (`pb_timeoff` and, only if you call into it,
  `pb_ess_workforce`). Check every active database can satisfy it — list in your report which modules you added so
  the release can verify they are installed on all five databases (do not assume).
- **D3 (team manager counts as the manager's step).** First study the approval engine for a sanctioned way to do
  this through its own API (for example: an existing "submitter is the approver" / self-exception / pre-approved first
  step option, or how tenants with independence switched off behave). Use only the engine's API. **If there is no
  sanctioned way without changing engine internals or writing engine lines directly, STOP that part**: implement
  everything else, make the team-manager path fall back to "goes to the usual chain", and describe the options and the
  smallest engine change in your report. Do not hack around APPROVAL-LOCK.
- **Excuse trap.** Make an approved full-day leave excuse the day even when the leave kind's unit is half-day or
  hourly, i.e. decide by the REQUEST being a whole day, not by the type's unit, in `_pb_excused_dates`
  (`pb_attendance_policy/models/day_evidence.py:53`). Keep half-day and hourly requests non-excusing. Add tests there.
  This is the only change allowed outside `pb_me_attendance_review` besides a small entry point per the bullet above;
  bump the versions of any module you touch.

### 4.5 Housekeeping
Quick guide text updated (EN + VI). Bump `review.js?v=`/`review.css?v=` and the manifest to `19.0.1.3.0`.

## 5. Standing rules for every user-visible string
- **The word "Odoo" must never appear in anything a user can see** (labels, errors, emails, request text).
- Very easy English, short sentences; every string via `t(english, vietnamese)` with a real Vietnamese twin; server
  errors raised from this module must be plain English (follow how the module words its existing errors).
- No customer names; no raw codes, JSON or field names on screen. Premium Payobook look, reuse Phase 1 components.
  Contrast ≥ 4.5:1, visible focus, works at 1440 / 768 / 390 px with no sideways page scroll.

## 6. Out of scope / safety
No Day off, Absent, half-day or hourly leave, attendance allowance. No changes to payroll, to how leave is approved
in general, or to engine internals. No data migrations. Do not touch `docs/deploy/` or release tools.

## 7. Checks (number them in your report)
1. `node --check` on review.js; `py_compile` on changed Python.
2. Tests (add to `tests/test_review.py` and the touched modules): attendance manager sends leave for a past no-punch
   day → `hr.leave` in `confirm` for the right employee/date/type, flagged backdated, engine request exists, row is
   Waiting with the leave pill, second send refused; approve → row excused (also when the row had review history);
   refuse → row back to needs review; team manager path per D3 (or the documented fallback); out-of-scope employee
   refused; day with a clock record refused; no balance / overlap give plain messages; full-day request on a half-day
   kind is excused once approved; half-day request is not. Run the touched modules' tests on a fresh throwaway local
   database `attreview_test` (see `~/odoo19/README.md`; you did this in Phase 1) and drop it after. Also run the
   existing `pb_timeoff` and `pb_attendance_policy` test classes that cover code you touched. Report real output lines.
3. Inline handler names all exist (same script as Phase 1).
4. No "Odoo" in user-visible strings; every new English string has a Vietnamese twin.
5. `git diff --stat` lists only the modules you intended.
6. Chrome on the local demo (`attreview_demo`, 127.0.0.1:8497 — restart it with the new code; logins in
   `/private/tmp/claude-502/s/599099632960/scratchpad/attreview_demo_login.md`; seed leave kinds/allocations and an
   approval route there as needed): walk 4.1–4.3 as attendance manager and as team manager at 1440 and 390 px.
   Leave the demo running with the new code.

## 8. Report (400 words or fewer)
What you built per 4.1–4.5, what you did for D3 (or why you stopped and the options), modules/dependencies touched,
real results of checks 1–6, what you could not verify, and any decision the owner must make. Long detail in
`docs/handovers/attreview/V2_PHASE2_REPORT.md`.
