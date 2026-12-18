# ATTREVIEW-V2 Phase 2 — report ("On leave" from the Attendance review drawer)

Status: built and checked locally (worktree `gitlocal-attreview2`). Not committed, not pushed, not released.

## 1. What was built

### 4.1 When "On leave" is offered
Server decides (`review.py::_leave_block`, exposed as `facts.can_leave` on `detail`). Offered only when all hold:
- single-day drawer (not bulk), manager in scope (`_scope()` + `_one()` unchanged);
- no leave request already waiting for this day, no other pending step (ask/suggest/correction);
- day published, not guarded (closed, inactive rules), not frozen (`pb.timesheet.freeze.frozen_map`), not in a
  `pb.wf.lock` locked date;
- no draft/submitted `hr.attendance.correction` for the day;
- no clock records at all (`_no_clock`: no `pb_attendance_id`, no corrected in/out, no punch on the day, and no
  next-day punch inside `capture_after` for a shift ending after midnight — the same reading
  `day_evidence._pb_excused_dates` uses, so an approved leave really clears the day).
Every leave op re-checks this under the row lock. Full day only.

### 4.2 Drawer
- Step 1 "What happened on this day?" — two choice cards, Worked / On leave, nothing preselected. Worked = the old
  body unchanged. On leave hides the times / shift / overtime / reason sections.
- Step 2 "Which leave?" — the kinds the person can use on their own page (`pb.ess.workforce._my_appliable_types`),
  ordered by `_pb_kind_order`, kinds with days left first. Each card: "N days left", "No days left" (disabled, not
  sendable), "Not counted", "Unpaid · not counted". Kinds counted in hours are left out with the note "Leave counted
  in hours is not shown here." First counted kind with days left is suggested, not chosen.
- Live sentence from a dry run (`leave_preview`): "1 day of Annual leave on Sat, 5 Dec 2026. 5.5 days left after
  this." + "This goes to <name> for approval." / team manager: "Your choice counts as your approval. It then goes to
  <next approver>." / kind needing only the manager: "Your choice counts as the approval, so the leave is approved."
- Optional note (≤300), primary "Send leave request", hint line, plain problems: no days left, overlap
  ("<Name> already has leave on this day."), not a working day in the calendar, nobody set up to approve, independence
  refusal (see D3). Raw server text is never shown (`_leave_plain`).
- After sending: toast "<name> · leave request sent", drawer moves to the next review day (or closes at the end).

### 4.3 After sending
- Board row pill "Leave request sent" with leave icon (VI twin), status Waiting; drawer shows kind, who it waits
  for, the note, and "View request" (`/my/team/approvals/<id>`) only when the viewer holds a seat or decided AND has
  an employee record (the approvals page needs one; without it the link only bounced to /my).
- No second request: every other op on the day is refused while the leave waits.
- Approved → `_pb_excused_dates` excuses the day; `_flags` drops it even when it has review history (excused
  reason 'leave').
- Refused / sent back / cancelled / deleted → day returns to Needs review; history shows "Leave request refused"
  (or sent back / cancelled) with the decider and their note. Every earlier decided request keeps its own line
  (`_log_lines`), so a second attempt does not hide the first refusal.
- Leave state is part of the row signature (`sheet.py`, only when set, so old confirmations keep their signature) and
  of the drawer `version` (`-<mark><lock_revision>`).

### 4.4 Server
- Ops `leave_options {id}`, `leave_preview {id,type}` (dry run in a savepoint, rolled back, mail-quiet),
  `leave {id,version,type,note}`. Reuses `_leave_vals`, `_preview_leave_core`, `_pb_backdate_verdict`
  (backdated flag + `_pb_alert_hr` for late entries, same as self-service), `hr.leave` create + `action_confirm`.
- Reason text: "Marked as leave by <manager> from Attendance review. <note>".
- New review event action `leave` with `leave_id` (Many2one hr.leave, set null).
- Excuse trap fix (`pb_attendance_policy/models/day_evidence.py`): a day is excused only when the REQUEST covers it
  whole — half-day request (am/pm edge) does not excuse that day; an hour request excuses only if it covers the
  shift start to end; a full-day request on a half-day-capable kind does excuse. Three new tests.

### 4.5
Quick guide paragraph (EN + VI) about Worked / On leave. `review.js?v=8`, `review.css?v=5`. Manifest
`pb_me_attendance_review` 19.0.1.3.0; `pb_attendance_policy` 19.0.1.5.1 → 19.0.1.5.2.

## 2. D3 — team manager's mark counts as the manager step
Done through the sanctioned door, no engine changes: after the leave is submitted, if the caller (not the
attendance manager path) holds an open seat on the active step, `pb.approval.inbox._record_decision(...,'approve')`
is called — the same call `/my/team/approvals/<id>/decide` makes. The engine itself enforces independence; we try
without, then with, an exception grant.
- Route independence off (as on the production tenant), or an admin-set exception grant, or a backup seat → works:
  the manager step is approved by the team manager, the request moves to HR lead. Verified in tests and in Chrome
  (decision row `mgr / approve / team.manager`, request pending at `hr_lead`).
- Independence on, no backup → the engine refuses; we then refuse to SEND (savepoint rolled back, nothing created)
  with: "Your approval rules do not let you approve leave that you send, and nobody else is named for this step. Ask
  the person who looks after approvals to name a backup for you." So no request ever ends up with nobody able to
  approve it.
- Smallest engine change if the owner wants team managers to mark leave on independence-on tenants: a route-level
  rule "a manager step is satisfied when the submitter is that step's only seat holder and is marking on behalf of
  their own report" (or auto-skip a step whose only seat holder is the submitter). Not built.
- Attendance managers (not a seat on the active step) → the usual chain, "This goes to <name> for approval."

## 3. Modules and dependencies
- `pb_me_attendance_review` — new depends `pb_timeoff`, `pb_ess_workforce`.
- `pb_attendance_policy` — `day_evidence.py` + tests + version.
- Release note: on the local demo DB neither `pb_timeoff` nor `pb_ess_workforce` was installed; upgrading
  `pb_me_attendance_review` auto-installed both. Before releasing, check on payobook, payobook_template, p0clone,
  rize, sudima that both are already installed; where not, the upgrade will install them (bigger change, risky tier).
  Release modules: `pb_attendance_policy`, `pb_me_attendance_review` (plus the two deps where missing).

## 4. Checks
1. `node --check review.js` OK; `py_compile` OK on review.py, sheet.py, day_evidence.py, test_review.py,
   test_work_recalculation.py.
2. Tests — fresh DB `attreview_test`, `-i pb_me_attendance_review`, tags `/pb_me_attendance_review,
   /pb_attendance_policy,/pb_timeoff`, then dropped. Result lines: see section 6.
3. Inline handlers: 169 snippets, 74 names, MISSING none (incl. chooseWhat, pickLeave, sendLeave).
4. 507 `t()` calls, 0 without a Vietnamese twin; added lines contain "odoo" only in imports and a guard.
5. `git diff --stat`: only `pb_me_attendance_review/*` and `pb_attendance_policy/{__manifest__.py,
   models/day_evidence.py, tests/test_work_recalculation.py}` (+ this report).
6. Chrome on `attreview_demo` (127.0.0.1:8497):
   - Attendance manager, 1440: choice cards, kind list (sorted, No days left disabled, Not counted, hours note),
     "not due to work" message on a non-working day, "Nobody is set up to approve" for a team whose manager has no
     login, send with note → toast, board pill "Leave request sent", Waiting count +1, waiting drawer (kind, waiting
     for, note, history).
   - Team manager: refused it on /my/team/approvals → day back in To review with "Leave request refused" + note;
     marked On leave again → "Your choice counts as your approval. It then goes to Linh Attendance Manager." → sent →
     AM drawer shows waiting for HR lead. HR lead approval → day gone from the board (week grid cell empty).
   - 390 (mobile emulation): one column, no sideways scroll (scrollWidth 390). 768: two-column kinds, no sideways
     scroll, Vietnamese text checked.
   - Contrast of new text 5.2:1 – 6.9:1; keyboard focus outline 3px on cards/buttons; no console errors.

## 5. Not verified / known limits
- Real tenants' leave kinds, allocations and routes; stock (non-engine) leave flow only by code reading
  (`_leave_route` names from manager / responsible).
- The approvals page "View request" for attendance managers without an employee record — link hidden instead.
- The To review inbox (non-drawer pane) does not offer "On leave"; the brief scoped it to the drawer.
- A no-punch day whose next-day clock-in falls inside the capture window still shows the old headline "Only one
  clock record for this day" while offering On leave (the review's wider window vs the payroll excuse rule).
- Approval time stamps on /my/team/approvals use the viewer's zone; review history uses the roster zone (existing
  behaviour).

## 6. Test output (final fresh run)
Fresh `attreview_test`, `-i pb_me_attendance_review --test-tags /pb_me_attendance_review,/pb_attendance_policy,/pb_timeoff`
(database and filestore dropped afterwards):

```
pb_attendance_policy: 70 tests 24.84s 14090 queries
pb_me_attendance_review: 24 tests 19.35s 10171 queries
pb_timeoff: 335 tests 193.03s 106789 queries
1 failed, 11 error(s) of 369 tests when loading database 'attreview_test'
```

All 12 failures are in `pb_timeoff` tests (code not touched by this phase): TestLeaveRules ×6 ("This time off has
already started" / "allowed for groups Time Off / Administrator"), TestWf2p6cSentBack ×4 ("Invalid language code:
vi_VN" — Vietnamese not loaded on a fresh local DB), TestHolidayJourney ×1 (no US working-hours calendar),
TestTimeoff2P5.test_t2_download_both_views ('OdooBot' user name in a fresh DB). Baseline proof: the same four classes
run on a fresh `attreview_base` with the UNCHANGED (HEAD) `pb_attendance_policy` and `pb_me_attendance_review` loaded
first in the addons path fail the very same 12 tests (`2 failed, 10 error(s) of 57 tests`); that database was dropped
too. So: 0 failures in `pb_attendance_policy` and `pb_me_attendance_review`, no new failure in `pb_timeoff`.

## 7. Round 2 (independent check notes)
1. No approval exception is ever used from this screen: `_leave_decide` makes one plain decision (`use_exception=False`);
   refused -> `_own_entry()` message, savepoint rolled back, nothing created. Test
   `test_leave_team_manager_never_uses_an_exception` (grant exists, no backup: no leave, no history, no decision,
   grant unused).
2. One-step route (kind needing only the manager): preview now says "Your choice approves this leave. Nobody else
   needs to approve it." (+VI). Test `test_leave_team_manager_one_step_route_approves` (preview self_step+approved,
   leave validated, day leaves the lists).
3. Attendance manager stuck as the only approver of a later step they would be approving for their own entry: the
   message now says so (`_own_entry`: "Your approval rules do not let you approve leave that you send, and nobody
   else can approve this step. Ask the person who looks after approvals to add another approver.") instead of
   "Nobody is set up". Verdict when On leave is offered: "No clock records for this day" (drawer only; next-morning
   taps keep the accepted reading).
4. Days before the joining date: On leave not offered ("This day is before <name> joined, so it cannot be marked as
   leave.").
5. New tests: other-company kind, hour kind and (where LEAVESETUP is installed) HR-only kind refused; HR alert for a
   past day by a team manager; independence on with a second HR-lead approver (HR lead is a GROUP role, so its
   "backup" is a second person in the group; the engine never reads a group's stored backup); multi-day half-day
   request (first/last half days not excused, middle day excused).
   New finding: on a company that has switched on leave approval PATHS (LEAVESETUP), the path itself leaves out the
   step of the person who entered the leave (`_lp_step_status` 'missing'), so a team manager's mark is not recorded
   as the manager approval; the request goes on to the next approver (HR) instead. Nothing gets stuck. Test
   `test_leave_team_manager_on_approval_paths`. Owner should know: D3 "counts as your approval" applies only on the
   standard time-off route.
6. Release helper `scratchpad/count_newly_excused.py` (read-only count, one JSON line). Demo result after seeding 4
   approved leaves (2 whole-day on a half-day kind, 1 morning-only, 1 hours 8-12): old 1, new 3, newly 2, both on
   the review lists as needing review.

Tests (fresh `attreview_test`, `-i pb_me_attendance_review,pb_leave_setup`, dropped after):
```
pb_attendance_policy: 71 tests 30.65s 16169 queries
pb_me_attendance_review: 32 tests 32.42s 16326 queries
0 failed, 0 error(s) of 93 tests when loading database 'attreview_test'
```

## 8. Round 3 (Chrome walk notes)
1. Nothing preselected: `leave_options` no longer returns a suggestion; the button stays off with "Choose the kind of
   leave" until a kind is picked.
2. Every leave sentence carries a stable key (`Said`/`refuse` in review.py; portal.py returns `code`; options return
   `problem_code`); review.js `said()` shows it in English or Vietnamese, unknown keys fall back to the server text.
3. Focus stays on the chosen kind / Worked / On leave card after a re-render (`keepFocus`, only when focus was lost).
4. The To review pane asks the same "What happened on this day?" and shows the leave panel; sending there toasts,
   moves on and reloads the lists.
5. Could not reproduce "neither tab" with the list op (it returns the day as Waiting, now asserted in a test). Two
   fixes for what the walker saw: tab counters update while the drawer stays open (`updateTabCounts`), and after
   working on a day from the board the list tabs count/open that day's month (they keep their own period, so a day
   in another month was in neither visible tab).
6. Demo data only: logins for the three other team heads (lead.cutting/painting/packing@demo.local, password as the
   others), one approved morning-only leave (overlap), one joining date after a flagged day.

Tests (fresh `attreview_test`, dropped after):
```
pb_attendance_policy: 71 tests 34.45s 16169 queries
pb_me_attendance_review: 32 tests 34.59s 16350 queries
0 failed, 0 error(s) of 93 tests when loading database 'attreview_test'
```

## 9. Round 4 (last review fixes)

1. Board saves no longer replace the list tabs' period. `afterDrawerSave` only sets it when no list period exists yet (`review.js` ~2761).
2. "Approved" now needs the leave itself to be approved. If the approval finished but the leave was not applied, the send is refused with the "could not be made" message, and the savepoint rolls everything back (`review.py` 402-405).
3. `_leave_block` refuses a reviewed (status 2) day with code `reviewed` (`review.py` 231). Added tests for the afternoon-to-afternoon half day, and for no approval request left behind after a blocked send.
4. The screen builds the "Marked as leave by <name>." line from data with t(en, vi). The stored request text is unchanged. The history time follows the screen language (`review.js` 1418-1440, 1688; `review.py` 592-600).
5. When the leave cannot be sent and there is no next day, the drawer shows a Close button (`review.js` 1673).

Tests on a fresh attreview_test, dropped afterwards:
```
pb_attendance_policy: 72 tests 17.64s 16314 queries
pb_me_attendance_review: 35 tests 19.94s 18139 queries
0 failed, 0 error(s) of 97 tests when loading database 'attreview_test'
```
Chrome (attendance manager, 1440 px):
- List period set to November 2026, then a board time correction sent for 17 Dec. The list stayed on November 2026, also after a reload.
- In Vietnamese, the pending leave on 17 Dec reads "… đã đánh dấu nghỉ phép. Phoned in sick." The history time reads "18 thg 12, 2026 · 12:02".
- A blocked leave on 1 of 1 days shows "Đóng" with a disabled send button. Close works. There were no console errors.
