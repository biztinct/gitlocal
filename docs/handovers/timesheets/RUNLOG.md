# TIMESHEETS redesign — run log

Goal: design mock-up (no product change) for the Workforce › Timesheets screens, for owner approval.
Mock-up: `docs/design/timesheets-redesign-poc.html` (standalone, made-up data).

## 18 Dec 2026 (Sydney) — route Fable + Claude, desktop only

| Task | Who | Model, effort | Time | Checked | Sent back |
|---|---|---|---|---|---|
| Trace today's screens (pb_time_hub TimeReview, pb_attendance_flow, pb_clock, pb_close, ot desk) | Explore finder | Sonnet 5.5, medium (cross-module trace) | 10:30–10:33 | facts used with file:line in the report | no |
| Design + write the mock-up | orchestrator | Fable 5.2 | 10:35–10:52 | node --check; logic stub (parts sum = normal + OT, parser cases) | — |
| Chrome walk, 11 checks | new tester | Sonnet 5.5, medium | 10:54–11:00 | 8 pass, 3 fail: leave panel never hidden (`hidden` beaten by display:flex), `.btn.sm` collided with smart-card `.sm`, three contrast pairs | fixed by orchestrator |
| Independent read | new checker | Opus 5.5, high | 10:54–10:58 | 14 findings: after-midnight times, excess shown on approved days, clocked-in count, readiness %, late hours in preview, typed values lost on redraw, night line position, Back, dead buttons, contrast, dialog role, wording, real department names | fixed by orchestrator, re-checked in Chrome |

## Facts worth keeping for the build

- Timeline and Hours grid are one OWL component (`TimeReview`, `pb_time_hub`), fed by `pb.time.review` `get_period` / `get_day` / `export_period`. Exceptions and Import are `PbAttendanceFlow` (`pb_attendance_flow`).
- Drawer timestamps are raw `str(datetime)`; zone comes from `Week._emp_tz` (calendar tz → employee tz → viewer tz → UTC), while day bucketing uses `_pb_local_day` (employee tz → company calendar tz → UTC). These two orders differ.
- Estimated excess is part of Recorded OT and exists only before approval; approval turns it into bonus hours.
- Corrections (`hr.attendance.correction`): the filer cannot approve their own; apply writes `hr.attendance` with `pb_entry_source='correction'`; locked days block submit and apply. No bulk actions and no link to leave exist today.
- Exception kinds today: missing punch, missing check-out, late, early leave. Public holidays may not be excluded from missing punch (unconfirmed).

## Open

Owner to review the mock-up and answer the five questions on its last tab. No build started.

## 18 Dec 2026, 11:00–11:15 — owner's first review

Owner's changes, applied by the orchestrator (Fable 5.2): removed the "Fix N at once" cards; empty clock boxes stay blank (no suggested time, no typing hints, no "Did not work that day?"); a click on a time box opens a time picker (hour, minute, AM/PM) so the format cannot be mistyped; added to the mock-up: Excel preview that follows the grid buttons with clock-in/out columns, Import tab with "Undo this import", and the 8.5 / 8 h 30 min switch. Fixed a slip from the earlier pass (single-row save threw before the redraw). Checked in Chrome by script: picker, save, undo, leave, day off, ask, bulk, Excel preview, import undo, no console errors. Chrome window stayed 500 px wide, so the full-width look of these changes was not re-inspected.

## Owner decisions, 18 Dec 2026 about 11:12 (answered on question cards)

1. Fixes to missing clock times: a fix by HR or payroll applies at once and is marked Edited; a fix typed by a manager still waits for HR to approve.
2. Convert to leave: becomes an ordinary leave request on the person's normal approval path; balance goes down only after approval.
3. "Use shift times" stays, on the row and on the bar for ticked rows. Empty boxes never show a suggested time.
4. Easier names: Overtime worked (was Recorded OT), Overtime approved (Approved OT), Over the limit (estimate) (Estimated excess), Bonus hours approved (Approved bonus), Night hours (Night premium). Normal hours unchanged. Applied in the mock-up.

## 18 Dec 2026, about 1:55 pm — owner decisions after the stage 1 build

- **A manager's fix goes to HR.** When the person who files a fix is the only approver the route names
  (a line manager fixing a direct report: "their manager" = the filer), the fix must wait for HR instead
  of ending "Stuck".
- **An added clock-out waits for approval like any other fix.** Today `_correction_minutes` counts 0 for
  an `adjust` that adds `new_check_out` to a punch with no check-out, so the default route (minutes >= 15)
  applies it at once for anybody, the employee's own day included (reachable by the un-menued
  Attendance Control action URL and by a manager on My team > Attendance). Owner: close both. Employee's
  goes to their manager, manager's goes to HR; HR and payroll still save at once from the row.
- Both go into stage 1 as a fix round after the independent check (STAGE1_CHECK.md).

## 18 Dec 2026, late afternoon — second check + owner decisions

- Fix round 1 done (321 tests green). Second independent check (STAGE1_CHECK2.md): everything asked
  holds; fix first for the review form showing UTC, plus smaller items.
- Owner: **a fix to your own day always waits for approval**, however small; small fixes for someone
  else still apply at once.
- Owner: **"HR" = everyone with HR or payroll rights** (as built); a client can name a person on their
  Approvals set-up.
- Fix round 2 (last) launched: STAGE1_FIX2_BRIEF.md.

## 19 Dec 2026, 1:20 am — stage 1 on main

- Fix round 2 done; third independent check: ship (STAGE1_CHECK3.md). Rebased onto origin/19.1
  (conflicts: two manifest versions → pb_time_hub 19.0.1.7.1, pb_me_attendance_review 19.0.1.3.1).
- Re-test after rebase (Sonnet): 358 tests green in five suites; pb_ess_workforce 9 old failures, same on main.
- pb_me_attendance_review is under the owner's ATTREVIEW-V2 hold: its small stage 1 part waits with that row.
- Next: server clone check (with the LIVE pb_me_attendance_review version beside the new modules),
  then ask the owner, then `tools/release.sh risky pb_wf_kit pb_attendance_flow pb_time_hub pb_ess_workforce upgrade`.

## 19 Dec 2026, 7:50 am — stage 1 LIVE on all five

- Owner approved release and lifted the ATTREVIEW-V2 hold; one combined risky release
  (pbrel-20261218-204049-49600), RESULT OK, about 557s down.
- Route migration: payobook / template / p0clone changed; **rize and sudima have edited routes and
  were left alone** (rize: default with independence off; sudima: manager review → HR for every fix).
  Open owner question: give rize the new step ("Their manager, or HR", own day always waits)?
- Next: stage 2 (convert to leave, day off, absent).

## 19 Dec 2026, late morning — stage 2 built; owner decisions

- Owner (about 8:00 am): **Rize keeps its own approval set-up** for clock fixes. Do not re-raise.
- Stage 2 built (STAGE2_REPORT.md); independent check running (STAGE2_CHECK.md).
- Owner: **"Mark as day off" is also for HR and payroll officers** (the cockpit's `_is_officer` people),
  from the Exceptions row only, with the reason kept; they get no wider roster rights.
- Owner: **line managers may "Convert to leave" for their team** (normal leave approval follows);
  day off and absent stay with HR / payroll / attendance administrators.
- Both go into the stage 2 fix round together with the checker's findings.

## 19 Dec evening — stage 2 released

- Check 1 fix first → fix round 1 → check 2 fix first → fix round 2 → check 3 ship (STAGE2_CHECK*.md).
- Decisions taken for the owner under "do not wait": paid public holiday with no clocks is not an exception and
  all three actions are refused there; convert to leave hidden from people without time off rights; nobody
  converts their own day; undo of a leave refused once an approver acted; helper lines cut.
- Orchestrator edit: `_leave_mode` refuses another company's person before any sentence can name them (check 3 #2).
- Rebased onto origin/19.1 (pb_timeoff → 19.0.1.26.1), pushed 7c73c094e; clone check clean; released 18:01 Sydney,
  pbrel-20261219-065743-2316, 187s down, OK ×5. Codex had the same row queued under an "all pending" approval;
  noted in PENDING that Claude's run held the lock.
- Follow-ups not built: check 3 findings 3, 4, 5 and minors.
- Stage 3: check 1 fix first (zone rule). Decision taken for the owner: the screen shows the zone pay uses
  (attendance policy zone → person → schedule → UTC). Fix round 1 running.

### 19 December 2026 · Stage 2 release checks by Codex

- One shared release at 7eddfcbbe. Read-only checks matched all 245 files for the five released modules
  and Help desk, and all six installed versions on each of the five databases.
- Private server clone, Chrome at 1440×1000 and 1440×900. Sample Sam on 16 December showed both shifts.
  Mark as day off cleared one shift and Undo restored it. Sample Lee's leave went to the other approver
  and stayed pending. Mark as absent saved for Sample Chris.
- **Phone follow-up for Exceptions** at 390×844. On Sample Jo, Mark as absent clips Reason and Save.
  The four-column grid leaves .xr-form at zero width in .pbaf-panel.exceptions (284 px available,
  361 px of content). Use desktop for now. Stack the controls on narrow screens and retest by touch.
- Clone suite with configured leave paths had 35 passes, one failure (17) and one skip (28).
  Test 17 assumes the manager is the only approver. With a separate HR fallback the request correctly
  stayed pending with HR and excluded the manager. With no independent approver, preview and save
  both blocked the request and no leave was created. Both original test methods passed separately
  on the plain approval route in a rolled-back clone transaction. Make the approval setup explicit in test 17.

## 20 Dec morning — stage 3 released; stages 4 and 5 under way

- Stage 3: check 1 fix first (zone drift) → fix round 1 (zone = attendance policy zone first) → rebased onto stage 2
  by the orchestrator (9 conflicts) → check 2 ship. Released 08:03 Sydney at f7f992270, 583s down, OK ×5.
- Owner decision 20 Dec: keep the zone rule as built; the three rize people with Sydney set by mistake were corrected
  to Asia/Kolkata (resource_resource.tz and res_partner.tz) on the owner's instruction.
- Follow-ups from STAGE3_CHECK2.md: portal Request a fix on a night shift leaves a broken draft (older, fix soon);
  screen vs Excel zone after a rules change; lock message date format; Draft badge contrast 4.2:1; raw error on a
  tampered portal day. Sydney daylight-saving night shows 0 hours for a night shift (older, attendance engine).
- Stage 4 built (04e758b38 on timesheets-s4), check running. Open owner question: should Normal hours exclude
  overtime that falls inside the clocked time ("14.17 +5")?
- Stage 5 building on timesheets-s5 (undo last import, path-to-payroll strip).
- Overnight stops: a permission pop-up paused the stage 3 checker ~7 h; the stage 4 builder stopped on an expired
  sign-in. Every brief now tells workers to write scripts as files and run them with short commands.

## 20 Dec afternoon — stage 4 released; stage 5 in second check

- Stage 4: check 1 fix first (Overall status disagreed with the day sheet; "Overtime approved" meant two numbers) →
  fix round 1 → fix round 2 (speed: status for the page, whole-period count in a second call) → check 2 ship.
  Orchestrator edits: portal fix form refuses equal times and anything over 16 hours; failed count shows a dash.
  Released 14:32 Sydney at 232be6a58 with Codex's pb_tenants row, 621s down, OK ×6 (boustead is now in the set).
- Decisions taken for the owner: Close & send to payroll keeps its own labels; Overall shows clocked hours with an
  "OT 5 h" tag and no plus; clock times on by default in Overall (mock-up had them off); "By hand" on the grid.
- Stage 5: check 1 fix first (undo could lose a day joined by pairing; strip count ignored filters) → fix round 1 →
  merged onto stage 4 by the builder (one "to fix" count function for strip, Exceptions, grid, tiles) → rebased onto
  main by the orchestrator (3 small conflicts) → check 2 running. Decisions: undo refused on confirmed/paid pay,
  allowed on draft pay with "must be calculated again".
- Follow-ups from STAGE4_CHECK2.md: grid vs Exceptions count above 400 people; stale count across two tabs;
  portal Fix column at 390 px; mixed "people / employees / Person" wording.

## 21 Dec 01:11 Sydney — stage 5 released; programme complete

- Fix round 2 (builder) → third check (new Opus high agent, interrupted once by the app closing, resumed) = **ship**. STAGE5_CHECK3.md.
- Squashed to 83d62a0e9 on 19.1. Claude clone at 515f59042: 5 modules, 104 s, zero errors, versions verified. `clone_cleanup.py register/finish` refused the clone (does not know `filestore/<db>/checklist/`); service stopped, db + folder left for Codex's review.
- Released pbrel-20261220-140053-5932 at 25df925cf, six databases, 618 s down, zero upgrade errors, jobs unchanged, logins 200. ssh link dropped mid-run (laptop slept); result verified from the server's run log.
- Follow-later from check 3: (1) pairing ~5x slower when several sources arrive before one run (clock_pairing.py per-source loop); (2) "N days updated" counts a day once per source; (3) refusal wording "changed or removed since" when a door machine added the clock-out; (4) preview says yes then undo fails with a raw "Cannot create new attendance record … hasn't checked out" sentence (rolled back). Not checked: phone width, Vietnamese, two people undoing at once. No signed-in live walk.
- Stray database `pw_joining_69b0f` on the server runs failing jobs — flagged in PENDING for Codex and to the owner.
