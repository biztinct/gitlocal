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
