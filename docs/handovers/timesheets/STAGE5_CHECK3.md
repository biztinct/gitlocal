Verdict: SHIP (no blocker found; four follow-later items below)

# TIMESHEETS stage 5 — third independent check (after fix round 2)

Branch `timesheets-s5`, tip `d959f676c`. Compared against `origin/19.1` (`6a81e33e0`; it differs from the
branch base only in `pb_client_setup`, `pb_payroll_ai_insights` and docs — none of the nine suites).
Checked on 20 Dec 2026 on the local copy, against my own copies only:
- `ts_s5c3_walk` (copy of `ts_s5_walk`, plus 460 extra people on shifts, see F2),
- `ts_s5c3_sbase` (copy of `ts_s4_walk`, upgraded to main's code),
- `ts_s5c3_snew` (copy of `ts_s4_walk`, upgraded to the tip).

`ts_s5_walk`, `ts_s4_walk` and `or8_walk` were only read (dumped). No product code was changed.
The machine restarted half-way (database crash recovery); every result below was re-run or kept from
a run that had finished before the restart.

## Short answer

- **BLOCKS 1 is fixed.** Undoing the later of two (or three, or four) punch files never removed the
  earlier file's days in any of 27 scenarios. After every undo the database matched a control where the
  undone file was never imported: records, worked hours, overtime, overtime lines, Exceptions rows,
  clock pay facts and every punch's state. A second pairing run changed nothing. No punch was ever
  left "counted" on a record that no longer exists.
- **Ordinary pairing did not change.** The same punches, paired in one run with no undo, gave the
  same records, hours, overtime, Exceptions and pay facts on main and on the tip in all 29 scenarios
  (several files, file + door machine, night shifts, double taps across files, older days, trust
  direction, manual records, unknown numbers). Door-machine-only pairing is identical down to the
  query count.
- **BLOCKS 2 is fixed.** With 468–477 people on shifts, the strip, the Exceptions badge, the Exceptions
  list (rows + "N more") and the Hours grid gave one number for week, fortnight and month, with and
  without a department, a person and a search. 0 mismatches.
- **Refused undos change nothing** (whole-table fingerprints identical) and name the person and day.
- **Suites:** see the table at the end — no new failures by name.

## Findings

### C3-1. Pairing several sources in one run is about 5 times slower. FOLLOW-LATER
**Repro** (`test_40_speed`, checker-only addon, rolled back): 60 people × 5 days; three punch files
(08:00 in / 12:00 / 17:00 out, each covering all 5 days) plus a door-machine punch for 30 people;
all uploaded before ONE pairing run.

| Code | Seconds | Queries | Records |
|---|---|---|---|
| main | 17.8 / 18.7 | 7,826 / 7,820 | 300 |
| tip | 95.8 / 90.1 | 34,013 / 34,001 | 300 |
| door machine only, 900 punches (both codes) | 18.0 / 18.3 | 7,820 / 7,820 | 300 |

**Why:** `pb_clock/models/clock_pairing.py:370-379` re-pairs a person once per source, each pass from
that source's first punch to the end. Three files that each span the whole week mean three
recomputes of the week. The builder's "speed unchanged" is true only for one source per run (and it
is). Results are identical; only time grows. On the server `limit_time_real = 1200` s, so one job
batch (≤ 5,000 punches) stays well inside the limit even at 5×. Worth knowing for a big history
upload of several machine files at once.

### C3-2. "N days updated" counts a day once per source. FOLLOW-LATER (cosmetic)
The run summary's `paired_days` is added up per pass (`clock_pairing.py:631-637` inside the per-source
loop). Example: one file with the 08:00 clock-in and another with the 17:00 clock-out → main says 1
day, tip says 2. Seen in 17 of 29 scenarios. Only "Re-pair this week" shows this number to a person
("2 days updated", `clock_lens.py:736-737`), and only when punches from two sources are still waiting.

### C3-3. A file whose day was then changed by a door machine cannot be undone, with a misleading reason. FOLLOW-LATER
**Repro:** file A brings 885's Wed 08:00 clock-in; the door machine sends Wed 17:00 before the job runs;
one pairing run; undo A.
Result: refused, "There is nothing left to undo: every record of this import was changed or removed
since." — but nobody changed it: the door machine's punch did, in the same pairing run. Nothing is
lost. Similar, and correctly worded: when a door punch later lands *inside* a file's day (Mon 12:00 on
a file's Mon 08–17 record), the undo refuses with "the clock record of CLK Worker 885 on Mon 9 Nov
also uses punches from another file or clock machine." Same for a number set later: file A (unknown
number) paired after file B → undo of B says "nothing left to undo" and A can never be undone either.
Suggest wording like "…was changed since (by a person or by later punches)".

### C3-4. Preview says yes, then the undo fails with a technical sentence. FOLLOW-LATER
**Repro:** file A has 227's Thu 08:00 (paired, open day); file B (latest) adds Thu 17:00 (paired, day
closed); a door machine then sends Fri 08:00 (paired, a new open day); undo B.
Preview: "Puts 1 back as it was. Removes 1 punch." Undo: "This import cannot be undone: Cannot create
new attendance record for CLK Worker 227, the employee hasn't checked out since 11/13/2026 08:00:00 AM".
Everything is rolled back (fingerprints identical), so no harm, but the preview promised it, and the
sentence is the platform's own (US date, "attendance record"). No "Odoo" in it. Not new in round 2.

### Not a finding: undoing an earlier file after a later one
The rule "only the latest import can be undone" is kept on purpose (builder's note). With the rule set
aside (test only), the earlier file's undo matched its control in 26 of 27 scenarios; the one other
(four files + door punches) failed with the C3-4 platform error and rolled back. Because the rule
blocks this path in the product, it is unreachable.

## What I proved held

### 1. BLOCKS 1 — undo removes only what that import caused (27 scenarios, all OK)
Checker-only addon `s5c3_check` (outside the repo), tip code, each case in a rolled-back savepoint.
"OK" = state after the undo equals a control where only the staying files were imported, AND no punch
left counted on nothing, AND one more pairing run changes nothing.

| Scenario | Undo last file | Then earlier files (rule set aside) |
|---|---|---|
| Two files, Mon / Tue, same person (check 2's S5) | OK | OK |
| Clock-in in A, clock-out in B, same day (S5d) | OK | OK |
| Same day, two halves 08–12 / 13–17 | OK | OK |
| Three files incl. a second person | OK | OK, OK |
| Door clock-in, file clock-out | OK | – |
| Door Mon, file Tue clock-in, door Tue clock-out | OK | – |
| File clock-in, door clock-out | refused safely (C3-3) | – |
| Night shift: in in A, out in B; and reversed | OK, OK | OK, OK |
| Double tap split across files (later / earlier / over three files / at clock-out) | OK ×4 | OK |
| B brings an OLDER day; older open day; older punch joins A's day | OK ×3 | OK |
| A open Monday closed by B's Tuesday | OK | OK |
| Chain over three files (open/close across files) | OK | OK, OK |
| Greedy regroup (B's earlier punch changes the day grouping) | OK | OK |
| Two people crossed between files | OK | OK |
| Unknown number → number set → new file (S5c) | OK | OK |
| Trust In/Out keys on | OK | OK |
| 21-hour day edge | OK | OK |
| Older file after a day already paired | OK | OK |
| Manual (week-grid) record on B's day | OK | OK |
| Four files + door punches, two people | OK | C3-4 error, rolled back |
| Older open day + merge | OK | OK |

Previews read e.g. "Removes 1 clock record. Removes 2 punches." / "Puts 1 back as it was. Removes 2
punches." Without the rule set aside, every earlier file says "Only the latest import can be undone."

### Refusals leave the database exactly as before
Whole-table fingerprints (count + md5 of every row) of `hr_attendance`, `pb_clock_punch`, the import
tables, the remembered punches, overtime lines and requests, messages and followers — before and
after each refused undo — identical in all four refusal cases:
- notes made the old way (pre-round-2, check 2's case): refused at preview and at undo;
- the same with the first guard switched off (test only): the after-apply guard raises, the savepoint
  rolls everything back, the import stays "done";
- a door punch inside a file's day (C3-3); the platform refusal (C3-4).

Sentence: "This import cannot be undone: the clock record of CLK Worker 885 on Mon 9 Nov also uses
punches from another file or clock machine." Person and day named; no "Odoo".

### `pb_pair_skip` / ordinary pairing unchanged (29 scenarios, main vs tip, one run, no undo)
Records (times, worked hours, overtime hours, validated overtime, status, expected hours, source,
auto-closed), punch states / work days / notes / links, overtime lines, Exceptions rows and clock pay
facts (`facts_many`, live): **identical in all 29**. Only the run summary differs (C3-2). The pairing
job with door-machine punches only (R16, R17 and the 900-punch speed run): identical, same query count.
`with_context(pb_import_noting=[])`: nothing else reads that key (`grep` over the repo); no side effect seen.

### 2. BLOCKS 2 — one count above 400 people
`ts_s5c3_walk` + 460 people on day shifts 30 Nov–31 Dec (a third late, a third on time, a third absent);
468 people on shifts in the week, so 68–77 people fall past the 400 list. As `demo_walk_hr`:

| Period | Whole count | Exceptions list rows + "more" | Badge | Strip (own count / handed over) | Hours grid |
|---|---|---|---|---|---|
| Week 14–20 Dec | 619 | 532 + 87 | 619 | 619 / 619 | 619 |
| Fortnight 7–20 Dec | 1,238 | 1,064 + 174 | – | 1,238 / 1,238 | 1,238 |
| Month Dec | 1,854 | 1,596 + 258 | – | 1,854 / 1,854 | 1,854 |

Also equal with a department (11 / 15 / 19), a picked person (1), a search matching everyone and a
narrow search. 0 mismatches. Slowest calls (month, everyone, while two suites ran): Exceptions data
8.2 s, strip counting by itself 4.3 s, strip with the number handed over 0.2 s, grid count 4.2 s.
On screen (Chrome): "Only the first 400 people are shown. 87 more to fix are not in this list. Pick a
department to see the rest." and the glance "619 open exceptions".

### 3. Smaller items (Chrome, `ts_s5c3_walk`, HR officer, 1556 px)
- **Tab switch:** Hours grid → Exceptions → Hours grid: the strip showed "–" with `aria-busy` and the
  badge was empty for about 12 s while the grid loaded, then "619 to fix" again. No old number.
- **"Pay must be calculated again"** (shell, rolled back): no payslip → no line; draft never worked
  out → no line; draft with a clock-hours stamp → "Pay for Dec must be calculated again."; stamp
  cleared → no line.
- **After an undo:** with the keyboard (Enter on "Undo this import" → focus "Keep it" → Tab → "Yes, undo
  it" → Enter) focus lands on the undone import's row with a visible 2 px outline. With the mouse the
  focus also lands there (no outline, as `:focus-visible` intends). The Done panel says "This import
  was undone / Removed 2 punches." The old footer line is gone. No console errors. No "Odoo" on the page.
- Two files uploaded before one pairing run: preview of B "Puts 1 back as it was. Removes 3 punches.";
  A says "Only the latest import can be undone."

### 4. Regression
- **White label:** no "Odoo" in any added user-visible string or `.po` msgstr in `origin/19.1..tip`.
- **Stage 4 figures:** see below.
- **Suites:** see below.

**Nine suites** (`pb_time_hub, pb_attendance_flow, pb_clock, pb_close, pb_hr_workforce,
pb_attendance_policy, pb_ess_workforce, pb_mission, pb_me_portal`), each on its own fresh copy of
`ts_s4_walk`, upgraded and run with `--test-enable`:

| Code | Tests | Failed | Errors | Minutes |
|---|---|---|---|---|
| main (`origin/19.1`) | 825 | 35 | 10 | 62 |
| tip (`d959f676c`) | 871 | 35 | 10 | 61 |

The 45 failing names are **identical** (`comm` of the two sorted lists: nothing only on main, nothing
only on the tip), and match the builder's 45. All 46 new tests pass. The failures by class:
TestEmployeeLoginPages 10, TestWeekEntry 5 (4 errors + 1 fail), TestConnectorHttp 5, TestT3bClockPages 4,
TestMyRequestsPage 3, TestMeHomePage 3, TestMeHomeCards 2, TestDisableHttp 2, TestWdgapQf3 2, and one
each in TestMeHome, TestMeHomeCardsPage, TestMeHomeSource, TestPbMePortal, TestP8Adversarial (the
Sunday-only `test_ack_week_only_touches_my_own_shifts`), TestPortalOnlyDoors, TestTimeoff2P5Ess,
TestWdgapQf3Http, TestWf2p6cAskAgainHttp — page / login / HTTP tests that fail on main too.

**Upgrade:** no ERROR or CRITICAL line during either upgrade except "inconsistent states … s5c3_check"
— my own checker addon, which was installed in those copies and not on the suite's path.

**Stage 4 figures**, same data on both copies, as `demo_walk_hr`, everyone, November and December
2026 (704 rows each, all pages): Hours grid rows and totals, "N to fix" (26 / 17), the screen Excel
("Download Excel") and the full report Excel, compared cell by cell — **identical** on main and tip.

## Not checked
- Phone width (the browser window would not go below its fixed size here); Vietnamese screens (only
  the server strings were translated in the builder's run; I did not re-check).
- Two people undoing at the same moment.
- A real cron run under the server's worker limits (C3-1 measured locally).

## Clean-up
Databases `ts_s5c3_sbase`, `ts_s5c3_snew`, `ts_s5c3_walk` and their file stores dropped; local server
stopped; checker scratch folder (scripts, dumps, code archive, test files) deleted. No screenshots were
saved to disk.
