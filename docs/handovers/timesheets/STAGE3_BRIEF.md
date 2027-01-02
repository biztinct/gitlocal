# TIMESHEETS stage 3 — the day view, one time format, one zone rule

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-s3`, branch `timesheets-s3` (from
origin/19.1; stage 1 is live and in this tree). Do not commit, push or deploy; do not start agents; do
not ask the owner anything — where a choice is open, take the option closest to the mock-up and the
fewest words, and list it in the report.

**Another builder is working on stage 2 in a different worktree** (`gitlocal-timesheets-poc`, branch
`timesheets-s2`: the Exceptions row gets Convert to leave / Mark as day off / Mark as absent; it edits
`pb_attendance_flow` (row JS/XML/SCSS, new `attendance_day_*.py`), `pb_close/models/close.py`,
`pb_attendance_policy/models/clock_payroll.py`, and a small part of
`pb_time_hub/models/time_review.py` and `learn_manifest.py`). Your work will be merged after it. To
keep the merge easy: do NOT touch the Exceptions row templates or `attendance_fix.py` /
`attendance_day_*.py`; keep edits to `time_review.py` and `learn_manifest.py` local and additive; put
new code in new files where sensible. Use your own database names (`ts_s3_*`) and your own server port.

Read first, in `docs/handovers/timesheets/`: `SHARED_NOTES.md` (rules, local test recipe, report
format), `RUNLOG.md` (code facts + every owner decision), `PLAN.md`, `STAGE1_REPORT.md`,
`STAGE1_CHECK3.md` (what checkers look for). The approved look is the mock-up
`docs/design/timesheets-redesign-poc.html` — open it in a browser: tab "Timeline and day view" (click a
day → the day sheet drawer with one row per person and ribbon bars) and tab "One person".

Standing rules: the word "Odoo" never appears in a user-visible string (identifiers are fine); very
easy English, few words; Lucide icons, no emoji; primary #5A4BB0, no gradients; one solid primary
button per bar; contrast 4.5:1; computer widths only (1280–1920); every tenant, demo data prefixed DEMO.

## A. The day view (owner: "clicking a day shows unfriendly stacked cards")

Workforce › Timesheets › Timeline is the OWL `TimeReview` in `pb_time_hub`, fed by `pb.time.review`
(`get_period` / `get_day` / `export_period`, `pb_time_hub/models/time_review.py`). Replace what a click
on a day opens with the mock-up's day sheet:
- A drawer (shared drawer component / pattern already used in the product) titled with the day
  (`Mon 14 Dec`), a one-line summary (N of M clocked in · late · no clock times · on leave), Back/next
  day arrows, and a close button; Esc closes; focus is trapped and returns to the day clicked.
- One compact row per person rostered or clocked that day: name, department, shift name and times,
  clock in and clock out as `07:30 AM` (raw punches, the person's own zone), a ribbon bar on a shared
  time axis (shift band behind, worked bar, overtime part, night part, late/early gap marked), and the
  hours for the day using the easier names (Normal hours, Overtime worked, Overtime approved, Over the
  limit (estimate), Bonus hours approved, Night hours). Leave, day off and (when present in the data)
  absent show as a quiet tag in place of the bar.
- Filter chips at the top (All · Needs a look · Late · No clock times · On leave) and search by name;
  sort by department then name; virtualise or page if a day has more than ~200 people — a 400-person
  day must open in well under a second after the data arrives.
- A row that is an open exception has a quiet link "Fix on Exceptions" that opens the Exceptions tab
  filtered to that person and day (use the hub's existing `onOpenLens` / seed door). Clicking a person
  opens the existing one-person view. Do not build editing in the drawer.
- Every raw punch of the day is visible on demand for a person (expand the row: each clock in / out
  with its source — time clock, phone, by hand — in `07:30 AM` form). This is the owner's "raw clock
  in/out visible against the employee".
- Empty day, loading skeleton, error + Try again.
- One batched RPC for the day (no query per person); extend `get_day` rather than adding a parallel
  path, and keep its existing callers working.

## B. One time format everywhere (owner: "HH:MM AM/PM … for all the times anywhere")

Every clock time a user can see in the Timesheets area reads `07:30 AM` (two-digit hour, AM/PM, no
seconds), and every date reads `Mon 14 Dec` (add the year only when the period crosses years):
Timeline, day view, Hours grid cells/tooltips, one-person view, Exceptions (already done), the old
correction composer behind "More options" (replace its raw `YYYY-MM-DD HH:MM:SS` text boxes with the
shared `WfTimeBox` picker from `@pb_wf_kit/js/wf_time_picker` and show no record number), Import
preview and results, Time clocks lens, the Excel export from this screen (real Excel times formatted
`hh:mm AM/PM`, not text, where a cell holds a time), the hub banner above the tabs (also change
"missing punches · missing punch-out" to the row names used on the Exceptions chips), and the employee
portal pages My Work › Timesheet / Clock / Request a fix (week header shows an ISO date today; typed
`HH:MM` boxes may stay but labels and shown values follow the format).
Put ONE formatter on each side (Python: reuse `clock_label` in `pb_attendance_flow`/a shared home;
JS: `clockLabel` in `pb_wf_kit`) and use it everywhere rather than local `strftime` / `toLocaleTimeString`.
List in the report every place changed and any place deliberately left (with the reason).
24-hour stays on the wire and in the database.

## C. One zone rule

Today the time shown uses `Week._emp_tz` (`pb_hr_workforce/models/attendance_weekentry.py:67-79`: work
schedule zone → person's zone → viewer's zone → UTC) while the day a punch is counted under uses
`hr.attendance._pb_local_tz` / `_pb_local_day` (`pb_hr_workforce/models/hr_attendance.py:47-48`:
person's zone → company work schedule zone → UTC), which stage 1 also uses for display and saving.
Make ONE rule for both showing a time and deciding its day: `_pb_local_tz` (person's zone → company
work schedule zone → UTC; never the viewer's zone). Route `_emp_tz` and every other display path in
the Timesheets area through it. Before changing anything, measure on the local demo data and report:
how many person-days would show a different time or move to a different day under the single rule
(group by cause). The change must not move any stored punch or recompute any published/closed
period's hours by itself; if totals in an open period would change, say exactly where and why.
Show the zone in plain words once per screen ("Times follow each person's work zone: Ho Chi Minh City
time (GMT+7)"; if more than one zone is on screen, name the count and show the zone on the row),
reusing stage 1's `_zone_label`.

## D. Small leftovers from stage 1's checks (same screens)
- Contrast below 4.5:1 on: late row minutes chip (3.94:1), corrections filter "/" hint (2.37:1),
  filter tab counts (4.2:1).
- Approvals inbox line "Raised by the system itself: Yes" on a fix a person typed: show who raised it.
- When a waiting fix sits with HR, list at most three names then "+N more".

## Numbered checks (report pass/fail with proof)
1. Tests: new tests for `get_day` (shape, batching — assert the query count does not grow with people,
   zones incl. a night shift and a person in another zone, raw punches and sources, rights: who may
   read whose punches is unchanged), the formatter, the zone rule; all suites green or the same old
   failures as origin/19.1 (name them): biz_approval_workflow, pb_attendance_flow, pb_close,
   pb_me_attendance_review, pb_time_hub, pb_hr_workforce, pb_attendance_policy, pb_ess_workforce.
2. Numbers: for the demo period, every total on Timeline, Hours grid, one-person view and the Excel
   export is identical before and after, except where section C says otherwise (list them).
3. Chrome at 1440, 1280 and 1920 px as an attendance officer: Timeline → day view on a busy day, a
   night-shift day, an empty day; filters, search, expand raw punches, arrows, keyboard only, Esc,
   focus return; no page overflow; console clean; contrast measured; a sweep of every Timesheets tab
   and the portal pages reading for 24-hour times, seconds, ISO dates, record numbers, "Odoo".
4. Speed: day view with ~400 people — server time and time to first paint.
5. PO gate (vi), lesson text (en + vi) describes the day view; versions bumped.

Report to `docs/handovers/timesheets/STAGE3_REPORT.md` (format in SHARED_NOTES), including the exact
module list for the release and a score against the design bar. Keep the walk database `ts_s3_walk`,
drop the others, delete screenshots.
