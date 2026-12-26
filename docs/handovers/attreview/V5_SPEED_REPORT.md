# V5-A report: month view, light summary first

Module `pb_me_attendance_review` only, 19.0.1.5.0 → 19.0.1.6.0. Nothing committed, pushed or deployed.

## Result against the target (450 staff × 1 month, local copy)

- **Payload ≤ 1.5 MB: met.** 7.29 MB → 1.21 MB.
- **Server ≤ 1.5 s warm: NOT shown.** Best median 2.1 s, fastest single run 1.63 s. The laptop was shared
  with other heavy jobs the whole time (load 8 to 370, processor sometimes slowed), so every time below is noisy.
  Processor time for the month fell from 3.7–5.1 s to 1.4–1.6 s in alternating runs.

## What was chosen

- For more than 7 days the page asks for a light answer: compact lists with shared tables. The page rebuilds
  the same rows from it, so counters, search, filters, calendar, list and select-all still work in the page.
- Opening a day fetches its full row through a new op, `timesheet_days {ids}` (at most 200 ids, same `_scope` and
  `_domain` checks, refused if any id is out of scope).
- The day version is still sent for days that can be confirmed or undone. `confirm_days` / `unconfirm_days` checks are unchanged.
- Day and week answers are unchanged.
- The server keeps the parsed calculation of each roster day in memory, keyed by database, roster row version and
  attendance row version. Access is still asked of the database on every call. Limit 40,000 days per worker
  process, at about 1.5 KB each plus a hash object that was not measured: allow roughly 60–80 MB per worker at the limit.
- Lookups are bounded by date instead of passing 13,000 ids.
- One new sentence (en / vi / id): "This day changed. Refresh the list to see it."

## Timings (server ms, warm, median of 5)

| Staff, user, period | Bytes before → after | ms before | ms after |
|---|---|---|---|
| 450, attendance manager, today | 287 KB, same | 540 | 516 |
| 450, attendance manager, week | 1.74 MB, same | 1,123 | 943 |
| 450, attendance manager, month | 7.29 MB → 1.21 MB | 5,469 | 2,097 |
| 450, team manager, today | 48.7 KB, same | 284 | 201 |
| 450, team manager, week | 290 KB, same | 447 | 295 |
| 450, team manager, month | 1.21 MB → 0.20 MB | 986 | 491 |
| 150, attendance manager, today | 96 KB, same | 322 | 536 (noisy, fastest 354) |
| 150, attendance manager, week | 580 KB, same | 588 | 533 |
| 150, attendance manager, month | 2.43 MB → 0.40 MB | 1,789 | 929 |
| 150, team manager, today | 17 KB, same | 234 | 161 |
| 150, team manager, week | 98 KB, same | 249 | 227 |
| 150, team manager, month | 406 KB → 67 KB | 434 | 300 |

- The 450 month before the change was also measured at 2,930 ms (quieter moment), 6,150, 6,207 and 8,206 ms.
  After the change: 1,790, 2,097, 2,258 and 3,066 ms, and 4,663 ms once under very heavy load.
- First call in a fresh process, 450 month: 9,524 → 4,483 ms (13,830 ms once under very heavy load).
- Database queries for the month: 57 → 44. Day and week: one more than before.

## Checks and real results

**Sameness.** Today, week and full month were byte-identical between old and new code, for the attendance manager
and a team manager, at both sizes. Light against full (state, counters, versions, every shown value): 0 different of
13,223 and 2,200 rows (450 staff), 4,421 and 738 rows (150 staff). Repeated on deliberately messy data (150 staff): 0 different.

**Memory of parsed days.** Compared warm with cold after raw writes, rollbacks, changes from another connection, time zone
and work rule changes, and a rewritten table: 0 differences.

**Tests, fresh database, final code.** 78 run, 77 passed, 1 failed, 0 errors. The failure is
`TestPortalReview.test_unplanned_day_review_and_scope` (`[] != ['2027-01-04']`). It fails the same way on the
unchanged code (72 run, 1 failed). The 6 extra tests cover the light answer, the new op with its scope, and the kept days.

**Chrome, 450-staff month.** Attendance manager at 1440 and 390 px, team manager at 1440 px. Passed: counters equal to the
server (1409 / 5978 / 370 / 5466), search, team filter, calendar, list, Show more, select all, bulk and single Confirm + Undo,
drawer with suggested times + next, On leave cells, colour key, no sideways scroll, banned word absent.
The team manager walk had no separate team filter or calendar Show more step.

- Click to drawn: 3.0–3.4 s at 1440 px (one 6.5 s, the first), 3.2–4.2 s at 390 px, about 0.95 s for the team manager.
- Confirming all 5,978 ready days at once took several seconds (median of the confirm calls 6.4–7.5 s). Not compared with the old code.
- **Console not fully clean:** one 500 error for the site icon `/web/image/website/1/favicon`. I put this down to the copied
  test database not having the icon file. That was not confirmed on another database.

## Changes to things that were already there

- `day_changes.py` (from another session): `_gaps` reads fewer fields and only people with a loose clock record.
- Two existing query-count tests now allow one more query on the first call after new days are added.
- `portal.py`: light answers are sent without spaces in the JSON.
- `_leave_*` in `review.py` and `leaveKinds` in `review.js` were not touched.

## Not checked

- Timing on a quiet machine, so the 1.5 s target is open.
- Click to drawn on the old page: the laptop went to sleep during that run, so there is no before figure.
- Saving a correction from the drawer in a light month (opening, suggested times and next were checked).
- Team manager at 390 px. Vietnamese and Indonesian were compared on the page, but not read by a speaker.
- The live server: speed, memory use, and whether it compresses answers.
- `attreview_demo`, named in the brief, no longer exists on this machine. I built own demo data (150 and 450 staff) instead.

## Left

- The largest remaining cost is reading clock records in `pb_attendance_policy` (`_pb_day_punches`, about 300–390 ms),
  outside this brief. The row version query is about 170–255 ms.
- Measure on a quiet machine or a server clone before saying the 1.5 s target is met.
