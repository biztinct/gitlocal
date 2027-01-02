# V6 speed report

**Targets met on the local copy, except the first look at a period with nothing kept yet (month 3.2 s, as slow as before).**
Not timed on the live server. Nothing committed, pushed or deployed.

**How.** Finished days are kept in a new table, `pb_team_day_kept`. Each piece carries a hash of everything it was worked out
from, made again on every call; any change means the day is worked out again by the same code. Nothing to clear, nobody waits.
Who may see what, confirmations, "at work now", suggested times, yesterday and today are never kept. Inputs: top of `kept.py`.
Readers of under a quarter of the staff use the old path, because the hash made them slower (186 → 462 ms); now equal to before.

**Attendance manager, server ms, old → new, median of 5, laptop load 5–18**

| Staff | Period | Warm | First after restart | Nothing kept (1 run) |
|---|---|---|---|---|
| 680 | day | 583 → 303 | 1,639 → 724 | 897 |
| 680 | week | 774 → 404 | 1,290 → 470 | 1,577 |
| 680 | month | 1,497 → 742 | 2,771 → 1,212 | 3,191 |
| 150 | day | 258 → 140 | 371 → 299 | 258 |
| 150 | week | 379 → 220 | 441 → 238 | 627 |
| 150 | month | 755 → 491 | 849 → 300 | 1,945 |

Bytes unchanged (680 month: 1,254,427). In a busier spell the 680 months took 1.3–1.8 s (old 2.6–3.8).

**Sameness, final code:** 2,094 web answers, old against new, 0 different, through changes to every input, a second open
connection, rollback and restarts. Part-of-shift hours leave changed nothing on screen in either version, so it proves little.

**Tests, fresh database:** 325 run, 1 failed: the known `test_unplanned_day_review_and_scope`.

**Upgrade, 30,096 roster rows:** 19 s with start-up, no manual step. Not tried at 400,000 (one new table, one index on clock records).

**Chrome, 680-staff November, 1440 and 390 px:** counters equal the server; search, calendar, list, drawer save, confirm and
undo work. Console: only a missing site icon (test copy has no stored files).

**Left / not checked**
- "Nothing kept" returns once per period after a change to attendance rules, shifts or this code. Only attendance managers keep days; a team manager's call can write the one row of clock numbers.
- People with unclear clock numbers are always worked out live.
- Needs PostgreSQL 14+ (docs say live has 16).
- Vietnamese and Indonesian not walked; no text or page script changed.

Versions: `pb_me_attendance_review` 19.0.1.7.0, `pb_attendance_policy` 19.0.1.9.0.

## Round 2, after the independent check

1. **A shift that changed hands.** Days with a review step by somebody outside the reader's team are worked out live for that reader. A second case with the same cause (a shift not over yet) is fixed too. The new test fails without the fix.
2. **A failed write** is undone and logged; the page still answers. Tested: refused, serialization, read-only.
3. **Storage.** One row per day, group and kind; a changed day overwrites its row. Six readers at once left no copies and nobody waited.
   The nightly clean-up also drops days whose shift is deleted, cancelled, moved or reassigned, at most 5,000 per step:
   20,000 rows 0.9 s, 100,000 rows 2.8 s.
4. **Clock record index: kept for growth.** No gain at 51,000 records. At 618,000: day 356 → 262 ms, week 557 → 445.
   Building it blocks new clock records for 0.9 s at 618,000.

**680 staff, new code (old in the same run), median of 5, load 5–10**

| | Warm | First after restart |
|---|---|---|
| day | 241 (462) | 353 (803) |
| week | 441 (789) | 545 (1,331) |
| month | 751 (1,457) | 789 (2,134) |

Round 1 week: 404 / 470; a repeat now gave 392 warm. Month with nothing kept: 1.6 s, or 4.0 s right after a restart (1 run).

**Sameness:** 5,577 answers, 0 different. **Tests, fresh database:** 328 run, only the known failure.

**Not checked:** Chrome not walked again (no page change); live server; clean-up through the real nightly job.
