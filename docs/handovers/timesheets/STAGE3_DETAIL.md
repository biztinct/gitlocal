# TIMESHEETS stage 3 — detail (day view, one time format, one zone rule)

Worktree `gitlocal-timesheets-s3`, branch `timesheets-s3`. Nothing committed, pushed or deployed.
Walk database kept: **`ts_s3_walk`** (local). Every other `ts_s3_*` database was dropped.
The short report is `STAGE3_REPORT.md`.

## 1. What changed

| Area | Files | Change |
|---|---|---|
| Day view (A) | `pb_time_hub/models/time_review_day.py` (new), `static/src/js/day_sheet.js`, `xml/day_sheet.xml`, `scss/day_sheet.scss` (new) | `get_day(..., sheet=True, employee_id=False)` extends the existing RPC (old callers get the old list). One drawer, two modes: a day (one row per person) and a person (one row per day of the period). Fixed number of batched reads (shifts, attendances, leave, exceptions, unpaired time-clock taps, day marks). |
| Day view wiring | `time_review.js/.xml/.scss`, `time_hub.js/.xml` | Timeline tile → day view; Hours grid name → person view; grid cell → person view with that day open. `Fix on Exceptions` → hub `openLens('exceptions', {employee_id, date})` (seed door) sets person + week and keeps the person drawer shut. |
| Drawer (shared) | `pb_wf_kit` `wf_drawer.js`, `wf_kit.xml`, `wf_kit.scss` | Opt-in `wide`, `trapFocus`, `ariaLabel`, `head` slot. Esc closes only the topmost drawer (all drawers). Focus returns to the opener. |
| One format (B) | `pb_time_hub/models/time_format.py` (new); `pb_wf_kit/.../wf_time_picker.js` | Python `clock_label` (re-exported from stage 1, not copied), `day_label`, `punch_labels`, `zone_words`; JS `clockLabel` (stage 1), new `clockOf`, `dayLabel`. |
| One zone rule (C) | `pb_hr_workforce/models/attendance_weekentry.py`, `pb_attendance_flow/wizards/attendance_import.py`, `pb_attendance_flow/models/attendance_exception.py`, `pb_clock/models/clock_lens.py`, `pb_ess_workforce/models/ess_workforce.py` | Every `_emp_tz` / portal `_tzinfo` / exception `local_day` / missing-check-out list now calls `hr.attendance._pb_local_tz` (person → company work schedule → UTC; never the viewer). |
| Leftovers (D) | `pb_attendance_flow` scss + `attendance_correction_approval.py`; `pb_filter_kit` scss; `pb_time_hub` / `pb_wf_kit` scss | Contrast fixes; inbox shows "Raised by: <name>"; at most three names then "+N more". |
| Tests | `pb_time_hub/tests/test_day_sheet.py` (new, 14 tests) | Shape, old shape, totals = Timeline, night shift, Sydney person, one-zone line, raw records + sources, query count 4 vs 16 people, person mode, rights, formatter, banner words, zone rule, three names, raised by, composer minutes. |
| Words | `i18n/vi_VN.po`: pb_time_hub +105, pb_attendance_flow +11; `learn_manifest.py` (Timeline + Hours grid only, en + vi) | |
| Versions | pb_time_hub 1.7.1→1.8.0, pb_wf_kit 1.6.1→1.7.0, pb_attendance_flow 1.7.0→1.9.0 (above stage 2's 1.8.0), pb_hr_workforce 4.26.1→4.27.0, pb_clock 1.6.4→1.6.5, pb_ess_workforce 1.7.5→1.7.6, pb_filter_kit 1.5.1→1.5.2 | |

## 2. Time format — every place

Changed to `07:30 AM` / `Mon 14 Dec` (year only when the period crosses a year):

| Place | How |
|---|---|
| Timeline tiles, period label, tile aria-labels | `dayLabel`; the period label always ends with the year ("Mon 14 Dec – Sun 20 Dec 2026") so the page says which year it is |
| Day view and person view (title, arrows, rows, clock records, shift times) | server `clock_label` / `day_label` |
| Hours grid cell tooltips and grid bar text | `cellTitle` / `dayText` |
| Hub banner ("missing punches · missing punch-out") | now the Exceptions chip names: "No clock-in or clock-out 3 · No clock-out 2" |
| Hub person drawer (week) day labels | `day_label` |
| Correction composer ("More options") | two `YYYY-MM-DD HH:MM:SS` text boxes → `WfTimeBox` pickers in the person's zone, "Clock out is the next day." note, zone line; no record number |
| Exceptions import preview + validation rows | `dayLabel` |
| Time clocks lens (missing check-out list, punch ledger, alerts, held-punch reasons, "week of", machine status) | `clock_label` / `day_label` / `clockLabel` / `dayLabel`; seconds dropped |
| Excel export | punch / roster cells were already real Excel times `hh:mm AM/PM`; text clock labels in the clock-reading columns now come from `clock_label`; date cells `ddd d mmm yyyy`; Time zone column in words; Definitions period in words |
| Portal My Work › Timesheet | week header "Mon 14 Dec – Sun 20 Dec 2026" (was ISO); day rows; fix status in words (was the raw state key) |
| Portal My Work › Clock | "since 07:30 AM", "In at / out at", "Last clocked out on Mon 14 Dec at 05:02 PM", the stale-session sentence, session start/end (were `14 Dec 2026, 07:30:12`) |

Left, with the reason:

| Place | Why |
|---|---|
| Portal "Request a fix" typed boxes (HH:MM, placeholder 08:00) | they are inputs, 24-hour typing is what the server parses; the brief allows it. A picker here is a follow-up |
| Portal shift acknowledgement page (`controllers/ack.py`, `'%A %d %B %Y'`) | not a Timesheets page; out of scope |
| Portal leave / overtime pages (ISO `date_from`) | not in the brief's list |
| Excel dates keep the year | a file stands on its own |
| Exceptions rows, `attendance_fix.py` | stage 1 already uses the one format; stage 2 owns those files |
| Week grid typed hours (pb_hr_workforce) | an input, not a shown time |
| Time clocks machine status "last seen" in the browser zone | the machine's zone is not the person's; only the format changed |

## 3. One zone rule — measured before the change (ts_s3_base = ts_s1_walk + HEAD)

701 people, 88 clock records (14 Dec 2026 – 8 Jan 2027). Viewer zone did not matter (same result for an HR officer in Ho Chi Minh City and for the admin).

| Cause | Person-days whose shown time changes | Person-days whose day changes |
|---|---|---|
| Person zone differs from their work schedule zone | 7 (one person: Dewi Anggraini, DEMO Farms — Sydney, schedule Jakarta; now shown in Sydney time, +4 h) | 0 |
| Viewer zone used as fallback | 0 | 0 |
| Person with no zone | 0 (the database does not allow a person without a zone) | 0 |

Totals do not move: hours were already counted per day with the same rule (`_pb_local_day`). No stored clock record moved; no published or closed period was recomputed (display and new-entry paths only). New entries now follow the rule too: week-grid default 08:00, file import, exception day, portal fix times.

Left on purpose: the pay-rule zone override in the export (`pb_policy_id.tz` — the payroll rule's own clock day), `_pb_shift_tzname` (roster), and the machine's own zone in the Time clocks punch ledger.

Seen during the walk (not changed, worth knowing): one portal login from a browser in another zone
moved that employee's own work zone (DEMO Chi Le became Sydney time). The walk database was put back.
A person's zone that follows whoever last logged in from where is a risk for the one zone rule.

## 4. Choices made (closest to the mock-up, fewest words)

- The period label always ends with the year ("Mon 14 Dec – Sun 20 Dec 2026"); every other date has a year only when the period crosses one.
- The one-person view opens inside the same drawer (Back returns to the day, with its chip, search and open rows).
- Fix on Exceptions opens Exceptions for that person and that week (the row's own day filter belongs to stage 2's files).
- Chips: All · Needs a look · Late · No clock times · On leave. "Needs a look" = any open exception or hours waiting after a rule change.
- More than 200 rows: the first 200, then "Show N more" (paging, not virtualisation).
- Day arrows and ←/→ never wait for a load; the newest day wins and its title shows at once.
- Approvals inbox: the old yes/no fact now steers the route only (hidden from the decider, true label "Started from the Exceptions list"); a new fact "Raised by" names the person, or "The system".
- Excel dates: `ddd d mmm yyyy` ("Mon 14 Dec 2026").
- The hub's week picker reads "14 – 20 Dec" (was "Dec 14 – 20"); its day pill "Mon 14 Dec".

## 5. Contrast (measured in Chrome, text against its real background)

| Item | Before | After |
|---|---|---|
| Exceptions minutes chip (late, rose) | 3.94 | 5.12 |
| Exceptions minutes chip (amber) | 2.86 | 5.68 |
| Corrections filter "/" hint | 2.37 | 4.76 |
| Filter tab counts | 4.20 | 9.92 |
| Hub tab count (Exceptions 9) | 3.94 | 5.12 |
| Hub banner text and button (amber) | 2.86 | 5.68 |
| Exceptions glance numbers (amber) | 3.19 | 5.68 on tint / higher on white |
| Day view totals line, Timeline note, grid bar, page counts, sort, "N employees" | 4.41 | 6.11 |
| Time clocks field labels | 4.02 | 5.5 |

| Import and composer sub-heading | 4.41 | 6.11 |

After the fixes the scan finds nothing below 4.5:1 on the day view, Timeline, Exceptions, Import and Time clocks.
Left: a disabled "Previous" button on the Hours grid (disabled controls are exempt) and a decorative amber dot.

## 6. Tests

Eleven modules run with `-u` and their tests. "Before" = a clean copy of the branch HEAD on its own database.

| Module | Before | After |
|---|---|---|
| biz_approval_workflow, pb_attendance_flow, pb_close, pb_me_attendance_review, pb_attendance_policy | all pass | all pass |
| pb_time_hub | all pass | all pass, +14 new tests |
| pb_hr_workforce | 5 failing | the same 5 (60 tests) |
| pb_ess_workforce | 9 failing | the same 9 (169 tests) |
| pb_clock | 7 failing | the same 7 (145 tests) |
| pb_wf_kit | 2 failing (TestP3aEmbeddability) | the same 2 (23 tests) |
| **Total** | **743 tests, 17 failed + 6 errors** | **757 tests.** First run: 20 failed + 6 errors; the 3 extra were old format checks (below), now updated. Rerun of the six changed-test modules (394 tests): only failures that are also in the baseline. |

Three older tests pinned the old format and were updated to the new one (expected): pb_clock `test_09_locked_day_holds_the_punch`
("Mon 2 Nov"), pb_clock `test_17b_forgotten_checkout_across_runs` ("07:30 AM"), pb_ess_workforce
`test_shift_times_are_the_employees_wall_clock_not_the_stored_utc` ("08:00 AM" / "05:00 PM").

Totals check (check 2): a new test proves the day view's six totals equal the Timeline tile for the same day; the
Excel export test still passes. Hours did not move under the zone rule (section 3).

PO gate (Odoo's PO reader + marker / placeholder / duplicate / "Odoo" checks): pb_time_hub (139 rows), pb_attendance_flow (530 rows),
pb_wf_kit, pb_clock, pb_ess_workforce and pb_hr_workforce — all clean. pb_filter_kit has 5 duplicate entries that
were already there (its PO file is not touched).

## 7. Chrome (officer `demo_walk_hr`, Timesheets week 14–20 Dec 2026, DEMO Walk Team)

At 1280, 1440 and 1920 px:

- Busy day (Mon 14 Dec, 8 people) opens from the keyboard (Tab to the tile, Enter) in about 0.8 s including the server; focus lands on Close.
- Night shift: DEMO Lan Do "10:00 PM – 06:00 AM", clock out "06:00 AM +1", bar in the night part.
- Empty day (Sat 19 Dec): "Nobody on this day … Next day". The day-after arrow is disabled on the last day.
- Chips: All 8 · Needs a look 2 · Late 0 · No clock times 2 · On leave 0, each filters correctly; a chip with nothing shows "Nobody in this group".
- "/" then "Lan" finds 1 row; expanding a row shows clock records, six hour tiles, overtime and "Needs a look".
- 60 Tab presses never leave the drawer. ←/→ step through the week; seven quick ← presses land on the right day.
- Esc closes, focus returns to the tile that opened it.
- Name → person view (7 days, six totals) → "Back to Mon 14 Dec".
- Fix on Exceptions → Exceptions filtered to that one person and week.
- Hours grid cell → person view with that day open. Composer pickers fill "07:25 AM"; no raw text boxes.
- No page overflow (drawer 1120 px), no console errors.
- Sweep of Timeline, day view, person view, Hours grid, Exceptions, composer, Import, Time clocks, and the portal
  Timesheet and Clock pages: no 24-hour times, no seconds, no ISO dates, no record numbers, no "Odoo".

Fixed during the walk: "/" in the day view also jumped to the hub search; quick arrow presses were dropped while a day loaded; the
shift column was too narrow at 1280; the time axis was worked out once per bar (froze a 400-person day for 3 s).

## 8. Speed (400 DEMO people on one day, 408 rows with the walk team)

| Step | Time |
|---|---|
| Server, `get_day` (32–40 queries, same count for 4 or 400 people) | 0.75–1.1 s; about 0.5 s of it is the period calculation the Timeline already does |
| Data arrives → first 200 rows painted | 130–200 ms |
| "Show 200 more" → 400 rows on screen | 0.54 s |
| Click → rows on screen, total | about 1.3 s |

## 9. Score against the design bar: 7.5 / 10

Strong: one drawer for day and person, every state designed (loading skeleton, empty day, empty chip, error with Try again,
200+ rows), plain words, full keyboard use, one time format and one zone everywhere a Timesheets user looks.
Short of "WOW": a 400-person day still waits about a second for the server, Vietnamese screens not seen in Chrome,
and the portal fix form still uses typed times.

## 10. Could not do / open

- Fix on Exceptions filters to the person and the week, not the single day (the Exceptions files are stage 2's).
- The hub reopens the last chosen person's drawer after a page reload (older behaviour, left as is).
- Shift acknowledgement page and the portal leave / overtime pages keep their old date style.
- Context bar labels are fixed English words.
- pb_filter_kit's Vietnamese file has 5 old duplicate entries.
- Server time for a 400-person day is about 1 s, half of it in the shared period calculation; making that faster is a separate job.
- Portal "Request a fix" still asks for typed HH:MM; a picker there is a follow-up.
- Vietnamese screens were checked through the PO gate only, not in Chrome.
- A person's work zone can follow their last browser login (section 3 note) — worth a decision.

## 11. Module list for the release

pb_time_hub, pb_wf_kit, pb_attendance_flow, pb_hr_workforce, pb_clock, pb_ess_workforce, pb_filter_kit.
Release after stage 2 (pb_attendance_flow 1.9.0 is above stage 2's 1.8.0; merging both needs the usual care in
`time_review.py`, `learn_manifest.py` and the two PO files). pb_wf_kit and pb_filter_kit are shared kits (styling touches
every screen that uses them), so treat the release as risky: final check on a server clone.
