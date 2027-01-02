# ATTREVIEW V3-C — month view speed: report

Branch `attreview-v3-speed`. Nothing committed, pushed or deployed.

## Result against the brief
| Measure of done | Result |
|---|---|
| Month call ≤ 1.5 s warm, ~450 staff | **Not shown.** Best clean series 3.0–3.4 s on a laptop throttled to 46–64% with load 8–40. About 3× faster than the old code under the same conditions. Re-measure on a quiet machine or the server clone. |
| Query count constant | Yes for roster rows (test). One exception, see "Left alone". |
| Response identical | Yes: 12 dumps byte-identical. |
| First paint ≤ 300 ms after data | Yes: 92 ms (75–107 ms to draw; old code 582–634 ms, measured while tests ran). |

## Data
`attreview_c_demo` scaled to 450 staff; November 2026 = 13,500 roster rows, 12,052 attendances (before variety edits).
Variety: draft, completed, closed day, approved week, pending correction, queued/review jobs, approved overtime,
joiners, different shift, single clock records, 7,939 confirmations made through the service. Unscaled copy = 150 staff,
4,050 rows over 31 days.

## Profile before (month, 450 staff, cProfile 11.0 s, 10.6 M calls, 97 queries)
- field reads one record at a time: 884,000 reads, about 5.5 s
- SQL 1.8 s: 24 attendance batches, 14 roster batches, 12 overtime batches (1,000 rows each)
- `_pb_day_punches` 1.7 s
- signature JSON 0.9 s, reading the stored calculation 0.48 s
- the 30-day history for time suggestions was read for every flagged person, needed or not
After: 2.6 M calls, 37 queries.

## Timings (server ms, median of 5, warm; bytes unchanged)
| Attendance manager | rows | bytes | before | after |
|---|---|---|---|---|
| 150 staff today / week / month | 149 / 746 / 4,043 | 81 k / 400 k / 2.19 M | 247 / 589 / 2,406 | 199 / 358 / 1,132 |
| 450 staff today / week / month | 450 / 3,138 / 13,493 | 248 k / 1.72 M / 7.43 M | 621 / 2,439 / 7,323 | 502 / 1,197 / 3,398 |

"Before" ran at a lower load than "after". Run back to back in one session, the 450-staff month was 10,106 before and
3,449 after (that run was one small step before the final code). Lowest median seen during the work: 3,033, of which
1,794 was Python time. A final alternating run was stopped: the laptop went to sleep with a thermal emergency.
Rough guess for a quiet machine, not a measurement: 1.3–1.8 s (the brief's quiet 1.3 s for 150 staff was 2.4 s here).

## Changes
- `sheet.py`: rows and attendance in one joined query of plain values (`plain`, `_sheet_lines`); overtime,
  confirmations and queue likewise; person, shift, policy, day and zone worked out once; suggestion history read only
  for days with one clock record (`_usual_times`); signature text written directly, same bytes as before.
- `read_proof`: per-process memory of the few values in a stored calculation, keyed by the SHA-256 of its exact text,
  at most 40,000 entries. The first month call in each worker process is slower than the warm figure.
- `review.py` `_flags`: reads its fields in one go. No rule change.
- `day_evidence.py`: `_pb_day_punches` groups in one pass, takes optional `groups`, reads clock events as plain values.
  The per-row cost was here; no rule change.
- `review.js`: search text and name order once per person, one kept sorted list per redraw, one counting pass, dates in
  words kept, bulk confirm no longer compares every row with every id. No visual or text change.

## Checks
1. `node --check` ok, `py_compile` ok.
2. Admin and team manager × today / week / month × both databases: `cmp` same, 12 of 12.
3. Fresh database: `114 post-tests`, `0 failed, 0 error(s) of 114 tests` (this module and `pb_attendance_policy`).
   Query test on the old code fails as it should: `36 != 31` (1,000-row batches).
4. Table above.
5. Chrome 1440 px, 450 staff: counters 1959/6383/58/5093 equal the server; search, team filter, calendar, list, Show 50
   more, select all, repeated issues, Confirm + Undo, drawer + next: worked. Console: no errors. Click to drawn: 3.1–3.2 s
   new, 18.6 s old (old was measured while tests were also running).
6. Only in-scope files changed. Server stopped, databases dropped.

## Not checked
Quiet-machine timing; team-manager login in Chrome (its data was compared); Vietnamese screen; phone width;
saving inside the drawer.

## Left alone
- `_leave_mark` asks one small query per day whose latest step is a leave request (`leave.exists()`), so queries grow
  with those days. `_leave_*` was out of bounds. The leave branch adds a second one in `_leave_is_part`. `leave_id` is
  `ondelete='set null'`, so both can likely drop `.exists()` after the merge.
- `pb_clock` `_code_index` scans a list per person (`value not in codes`); a set would save a little.
- `review.py` test-merged with the leave branch as it stood that evening: no conflicts. `tests/__init__.py` will need
  both import lines. `review.js` was not test-merged.
- The orchestrator must bump the module versions and the `review.js` cache key, or browsers keep the old script.
