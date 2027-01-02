# MOBILEAPP P4: no signal — a clear notice, and clock-ins kept and sent later

Start only when the orchestrator says P3 is committed on this branch. Read first, fully: `MOBILEAPP_PROGRAM.md` (owner
decision OD4), `MOBILEAPP_LEDGER.md` (R1-R12, traps), `MOBILEAPP_FACTS.md` (F4 clock), `MOBILEAPP_FACTS_HUDDLE.md`
("Offline" section and trap 4), the earlier handovers and reports. Work folder:
`/Users/adity/Documents/GitHub/gitlocal-worktrees/mobileapp`. Do not commit, push, deploy or start agents.

## Goal
With no internet the app says so plainly instead of showing a browser error, and a person can still tap Clock in or
Clock out: the phone keeps the punch with its real time and sends it when the signal is back. HR sees such punches
marked "Sent late".

## Verified facts (do not work these out again)
- Punch time today is the server's `fields.Datetime.now()`; there is no device-time, offline or late field on
  `hr.attendance` (`pb_ess_workforce/models/ess_workforce.py:1460-1525`, stock `_attendance_action_change(geo)` at `:1519`).
  `pb_entry_source` (Selection, `pb_hr_workforce/models/hr_attendance.py:16`) is `portal` for self-service check-ins.
- `clock_toggle` guards: explicit `action` in/out + `attendance_id` of the latest row; stale forms answer `already` /
  `changed` (same file). It locks the employee row to serialise punches.
- No IndexedDB and no Background Sync anywhere in our modules; iPhone has no Background Sync at all. The existing
  pattern is a small localStorage queue replayed when back online: `pb_training/static/src/js/portal_lesson.js:19-28`.
- The `/my` worker (`/my/app-sw.js`, P2/P3) answers failed navigations with a static offline page and caches no personal page.
- Location is optional and only when the company keeps locations (`clock.js`, 4s timeout).

## Design

### A. Server (`pb_ess_workforce`)
- New fields on `hr.attendance`: `pb_in_captured_at`, `pb_out_captured_at` (Datetime: the phone's time of the tap),
  `pb_in_late_seconds`, `pb_out_late_seconds` (Integer: how long after the tap the server received it),
  `pb_sent_late` (Boolean, stored, computed: either late value above 120), `pb_in_offline_uid`, `pb_out_offline_uid`
  (Char, indexed: the phone's id for that punch, for idempotency).
- New route `POST /my/work/clock/offline` (jsonrpc, auth='user'): body `{punches: [{uid, action: 'in'|'out',
  captured_ms, lat, lng}]}`, at most 20 per call, processed oldest first for the caller's own employee only.
  For each punch, inside its own savepoint:
  1. If a row already carries this `uid` -> result `done` (idempotent; a retry never double-punches).
  2. Refuse with a plain reason when: clocking is off for the company; `captured_ms` is more than 2 minutes in the
     future (phone clock wrong) -> use server time instead and keep going, flagged late; older than 24 hours ->
     `expired`; the action does not fit the state at that time (e.g. `in` while already clocked in) -> `skipped`;
     stock constraints fail (overlap, out before in) -> `conflict` with the stock message replaced by
     "This clock time clashes with another one. Ask your manager to fix that day."
  3. Otherwise write the punch with `check_in` / `check_out` = the captured time (not the receive time), the
     captured and late fields, the uid, `pb_entry_source='portal'` on check-ins, and location under today's rules.
     Do it through the stock method where possible, then correct the time in the same transaction; keep the employee
     row lock used by `clock_toggle`.
  Return per punch `{uid, result, message}` plus the fresh `get_my_clock()`.
  Rate-limit to 10 calls a minute per user. Never trust an employee id from the body.
- HR visibility (administrator self-service): wherever HR already sees the punch source label ("Self-service") —
  find those screens (start from the usages of `pb_entry_source` in views of pb_hr_workforce, pb_attendance_flow,
  pb_time_hub, pb_me_attendance_review) — add a small amber "Sent late" chip with a hover text
  "Clocked at 8:57 am on the phone with no signal. Received at 9:40 am." (times in the viewer's zone), and a filter
  "Sent late" on the attendance list. If a screen is a standalone page with its own build, add only the list filter
  and the field in the stock attendance form, and say so in the report.

### B. Phone side
- Offline detection: `navigator.onLine` plus failed fetch; a slim dark bar under the top bar on every `/my` page:
  "No internet. Some things will not load." It goes away when back online. (`pb_me_portal_website`.)
- The static offline page served by the worker (P2) becomes a small offline Home: the same bar, the company app name,
  a clock card that works from the queue (below), a "Try again" button, and — only if present — a short
  "Saved at {time}" block. That block is written to localStorage by the Home page each time it loads online and
  holds ONLY: first name, clock state and since-time, next shift day and hours, annual leave days left. Never pay
  amounts, never requests, never other people. It is removed on sign-out and when a different user signs in
  (store the user id with it and compare), and ignored when older than 7 days.
- Queue: key `pbme.punch.queue.<user id>` in localStorage (try/catch; if storage is unavailable, offline punching is
  not offered and the button says "No internet. Try again when you have signal."). Each entry
  `{uid (crypto.randomUUID or fallback), action, captured_ms, lat, lng}`. The offline action is chosen from the last
  known state (saved block or last queued punch), so in/out alternate correctly.
- Tapping the clock button on the Home while offline (the form post would fail): queue the punch instead, show
  "Saved on this phone. It will be sent when you have signal." and an amber chip "Waiting to send" with the time.
  The card then shows the next action. At most 4 waiting punches; after that the button is disabled with
  "Too many waiting. Find a signal first."
- Replay: on `online`, on page load of any `/my` page and every 60 seconds while entries exist, post the queue to the
  route. `done` entries are removed and a message shows "Sent: clock in at 8:57 am." Entries answered `expired`,
  `skipped` or `conflict` are removed and shown once with their message. A 401 / sign-in redirect keeps the queue
  (it is sent after the next sign-in, unless older than 24 hours). Network failure keeps the queue.
- The worker must NOT intercept or cache this POST.

## Out of scope
Offline viewing of payslips or any other page, breaks, geofencing, Background Sync API, changes to `clock_toggle`
behaviour for online punches.

## Files in scope
`pb_ess_workforce/**`, `pb_me_portal/**`, `pb_me_portal_website/**`, and the smallest view edits in the modules
that show the punch source to HR. Tests and `.po` files. Version bumps (R8).

## Tests
1. One queued `in` writes a row with `check_in` = captured time, late seconds right, `pb_sent_late` true above 120s, source portal.
2. Same `uid` sent twice -> one row, second answer `done`.
3. `in` then `out` in one call -> one closed row with both captured times.
4. Future time -> server time used; older than 24h -> `expired`, nothing written; clocking off -> refused.
5. `in` while clocked in -> `skipped`; overlap -> `conflict` with the plain message; one bad punch does not block the next.
6. Another user's employee can never be punched; more than 20 punches or 10 calls a minute refused.
7. Online `clock_toggle` tests still pass unchanged.
8. Node tests for the queue logic (alternation, cap of 4, replay removing done entries, 401 keeps the queue, user switch clears the saved block).
9. Source tests: the saved block writer contains no pay fields; worker does not handle POST; every string has vi_VN and id_ID entries.
Run what you can; say exactly what you could not run.

## Report
`docs/handovers/mobileapp/MOBILEAPP_P4_REPORT.md`, 300 words or fewer.
