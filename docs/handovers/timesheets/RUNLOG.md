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
