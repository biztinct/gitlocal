# Timesheets stage 5 — independent check

Checker: independent agent, 20 Dec 2026. Code checked: branch `timesheets-s5`,
commit `7484fbb16` ("TIMESHEETS S5: undo the last import; path-to-payroll
strip") against its parent `f37bfa109` (stage 4). Work done on copies of
`ts_s5_walk` (`ts_s5c_a`, `ts_s5c_t1`) and of `ts_s3_walk` (`ts_s5c_base`,
`ts_s5c_new`); `ts_s5_walk` itself was not changed. No code was changed.

## Verdict: **fix first**

Most of it is good. For ordinary files the undo is exact: before-import and
after-undo snapshots of clock records, worked hours, built-in overtime lines,
overtime requests, Exceptions rows, clock pay facts and the pay fingerprint
were **identical** (days file, punch file, two companies, duplicates, a file
overlapping existing punches). The latest-only rule, the closed-day refusal
(night shift counted on its own day), double clicks, roles, forged ids and the
other company are all handled. Wording is plain, Vietnamese is complete, no
"Odoo" anywhere.

Two things should be fixed before release:

1. **A punch-file undo can silently lose a machine clock record (a worked
   day).** Reproduced (F1).
2. **The strip's Exceptions count disagrees with the Exceptions tab on the
   same screen** when a person is picked (strip "7 to fix", tab and banner
   "1"). The brief asked for exactly this to be compared (F2).

Everything else can follow later.

---

## Findings — most serious first

### F1. Undo of a punch file can lose a machine clock record for good, without a word — **blocks release**

- **What I did.** Punch file A (machine data): Wed 18 Nov 08:00–17:00 (Vietnam
  time). Then file B: one stray tap Tue 17 Nov 20:00, plus Fri 20 Nov 08:00 and
  17:00. Pairing runs. HR then fixes Friday by hand (+30 min). Undo B.
- **What happened.**
  - Pairing joined Tuesday's 20:00 tap to Wednesday's punches (within the
    21-hour day span), **deleted Wednesday's record** (pairing's "orphan"
    step) and made a new Tuesday-evening record. The deletion is **not noted**
    on file B.
  - The confirm said: "Puts 1 back… Removes 1 punch. Keeps 2 punches… Leaves 1
    as it is: someone changed it after the import." Nothing about Wednesday.
  - After the undo, the person has **no clock record on Wednesday 18 Nov**.
    Wednesday's two machine punches stay in the punch list with no record and
    a wrong day (17 Nov). Pay fingerprint, Exceptions and the Hours grid all
    change against the state before file B.
  - Cause: the undo only re-pairs people who have NO record left alone
    (`pb_clock/models/import_batch.py:60-67`, "people with a record left alone
    are not paired again"). Without the hand-fixed Friday (same test, no fix)
    the re-pair rebuilt Wednesday with the same times but a **new record id**
    (old id gone, its link to file A lost, pay fingerprint different, so a
    computed payslip must be recomputed).
  - Same family, the builder's known gap, confirmed: a machine record with no
    punches behind it (Thu 19 Nov 08:00–17:00) for a person in the file is
    deleted by pairing during the import and **not restored** by the undo, and
    the confirm does not mention it. It also disappears from pay ("Clock hours
    outside a shift" blocker gone, fingerprint changed). This only hits
    machine-source records on or after the file's first punch for that person
    that no punch supports — leftovers that the next machine sync for that
    person would also delete. Low risk on its own, but silent.
- **What should happen.** Whatever pairing deletes or rewrites while pairing a
  file's punches is noted on that import (with the values before) and put
  back by the undo — or the undo refuses for that person and says so. The
  confirm numbers must include it.
- **Where.** `pb_clock/models/clock_pairing.py:414-430` (orphans deleted,
  not noted), `:571-589` (only the day that holds a new punch is noted);
  `pb_clock/models/import_batch.py:51-69`.
- **Confidence.** High (reproduced twice on `ts_s5c_a`, rolled back).
- **How likely.** Needs a punch file whose tap falls within 21 h of another
  day's first punch (an evening or stray tap, a night shift) — common with
  machine exports — and, for the permanent loss, any hand fix on another day
  of the same person from that file before the undo.

### F2. Strip and Exceptions tab show different counts when a person is picked — **blocks release**

- **What I did.** Chrome, HR officer, DEMO Walk Team, week 14–20 Dec, picked
  DEMO Khanh Bui (the shared person filter), Exceptions tab.
- **What happened.** Tab badge "1", yellow banner "1 entry needs review",
  queue "All 1" — strip "Exceptions fixed · 7 to fix". Without a person they
  agree (7 / 7 / 7), also for the month.
- **Why.** The strip sends only the period and departments
  (`pb_time_hub/static/src/js/time_hub.js:151-160`); the board and the hub
  summary also take the picked person (`get_hub_summary(…, employee_id)`).
- **What should happen.** The strip follows the same person filter (or says
  "whole team" when a person is picked). The same applies to the Timeline /
  Hours grid name search, which the strip also ignores.
- **Confidence.** High.

### F3. Undo can change days already in an approved pay slip, while the strip says "Sent to payroll" — can follow later (owner decision)

- **What I did.** Imported a day, made a payslip for that month and set it to
  done (no Close lock), asked for Undo.
- **What happened.** Strip: "Sent to payroll · 1 payslip". Undo: allowed
  ("Removes 1 clock record."). The refusal only reads the Close lock
  (`pb.wf.lock`), as the brief said. Stored payslip figures do not change; a
  clock-hours payslip that is not yet approved cannot be approved until it is
  recomputed (fingerprint check, `pb_hr_payroll_formula/models/clock_source.py:445-455`).
  The user is **not told** at undo time that pay must be recomputed.
- **What should happen.** Decide one meaning of "sent to payroll": either the
  undo also refuses (or warns) when a non-cancelled payslip covers a touched
  day, or the strip's step 5 counts Close locks, not payslips. Add one line to
  the confirm when a payslip covers the days: "Pay for these days was already
  worked out. Work it out again after the undo."
- **Where.** `attendance_import_batch.py:234-262`; `payroll_path.py:206-219`.
- **Confidence.** High.

### F4. Approved overtime that existed BEFORE the import blocks the undo of that day — can follow later

- **What I did.** Walk team week 14–20 Dec: imported 34 rows (16 added, 18
  skipped as overlaps/duplicates), undo.
- **What happened.** 15 removed; DEMO Lan Do's added record on Wed 16 Dec was
  kept: "Leaves 1 as it is: a fix, approved overtime or an approved week
  depends on it." The approved overtime on that day pre-dated the import and
  belongs to her night shift; nothing depends on the imported record. That
  wrong record can now only be removed by hand.
- **Where.** `attendance_import_batch.py:332-344` (any approved overtime on the
  person's day, whenever approved).
- **Should.** Count only overtime approved after the import (compare with the
  import's date), or tie it to the record.
- **Confidence.** High.

### F5. The strip shows counts the reader cannot see — can follow later

- HR officer (attendance officer, not manager): strip "Overtime approved · 1
  waiting" (month, whole company: "70 waiting"); the same user's own read of
  overtime requests returns 0. "Sent to payroll · N payslips" is also counted
  without the reader's rights. Steps without access correctly have no link,
  but their numbers still show. `payroll_path.py:158-160, 207-213` (sudo
  counts). Low sensitivity (numbers only, no names).

### F6. Smaller points — can follow later

1. **"Nothing waiting" while overtime is in draft.** The strip counts only
   `submitted` overtime. On the 400-person month it said "Overtime approved ·
   Nothing waiting" with 3,923 draft overtime requests in the period, and
   draft overtime still blocks the clock pay run ("overtime waiting",
   `pb_attendance_policy/models/clock_payroll.py:327-329`). The step then
   looks done when payroll will refuse. `payroll_path.py:158-160`.
2. **A record deleted by someone after the import is not mentioned** in the
   confirm (counted as `gone`, never shown). Numbers otherwise matched what
   happened in every case.
3. **After an undo, a restored record still points at the undone import**
   (`pb_import_batch_id`), not the import before it. Harmless today.
4. **A forged id like "12abc"** gives a raw technical error instead of "This
   import no longer exists." (`attendance_cockpit.py:803`, `int()`).
5. **The refusal sentence says "is sent to payroll"** for any closed day,
   including a day only closed, not sent.
6. **Timeline says "8 days to review"** right under a strip that says "7 to
   fix" (different measures: days vs entries). Two numbers for one idea on one
   screen.
7. **Every import (also failed / empty ones) adds a list row and a chatter
   message**; a file that adds nothing appears as "Nothing added" and pushes
   real imports down the six-row list.
8. **Pre-existing, not stage 5:** the Import "Check" table rows render
   squashed and faded (row class `.vr` collides with Bootstrap's vertical-rule
   helper `.vr`: width 24 px, opacity 0.25). Since July. Worth a one-line fix.

### Compared with the mock-up ("less chaos")

- The mock-up's strip **replaces** the yellow warning bar. The build keeps the
  yellow bar **and** adds the strip, so "7" is said three times above the
  queue (strip, tab badge, yellow bar) on Exceptions and Import.
- Five steps instead of the mock-up's three ("Clock records in" and "Sent to
  payroll" are extra); the percentage meter was dropped (good).
- The mock-up shows the latest import only; the build lists six with two
  footer sentences. The footer "Only the latest import can be undone…" shows
  even when nothing can be undone.
- On a phone only the current step shows and the period is hidden (below
  1100 px), so the reader does not see which week the step is about.

---

## What was proven (all on copies, rolled back unless said)

Snapshot = every clock record of the people (times, worked hours, built-in
overtime hours/status, source), built-in overtime lines, overtime requests,
Exceptions engine rows for the week, clock pay facts (`facts_many`, live) and
pay fingerprint per person, punch list states.

| Case | Result |
|---|---|
| Days file, created only, incl. a 22:00–06:00 night row | identical |
| Days file over existing punches + duplicate + overlapping row in the file (walk team) | identical except F4 |
| Days file across two companies (user with both) | identical; other company's officer cannot see or undo it; a closed day in the 2nd company refuses |
| Night shift Fri 22:00–Sat 06:00, Close lock Fri / Sat | Fri refuses, Sat allowed (record belongs to Fri) |
| Punch file, created only, duplicate line | identical |
| Punch A then B changing the same record; undo B | back to A's values; A then refused ("Only the latest…") |
| Punch file closing an earlier open day | open day reopened exactly |
| Punch file regrouping a day (same day) | put back exactly |
| Undo before pairing ran | identical (punches removed) |
| Punch tap regrouping into another day | F1 |
| Skip and tell: hand edit, pending correction, approved overtime request, deleted record | skipped and counted as said; deleted not mentioned |
| Two simultaneous undos (two real transactions) | first undoes; second gets a serialization error (retried by the server → "already undone"); one chatter line |
| Superuser, sudo with a user | refused ("…a person who is signed in.") |
| Employee, line manager, portal, other-company officer (RPC) | refused / empty list / no line rows readable |
| Payroll manager without attendance rights | may undo (per brief) |
| Failure mid-way | no catch-all, no commit; the request rolls back (code reading) |

## Bookkeeping and data

- New: `pb.attendance.import.batch`, `pb.attendance.import.line`,
  `hr.attendance.pb_import_batch_id`, `pb.clock.punch.import_batch_id`.
  Read-only access for attendance officer, payroll manager, HR manager,
  system; global company rules on both. Writes only via sudo after checks.
- Growth: one batch row + one line per created/changed record + chatter
  messages per import (2,000-row file: 1 import row, 2,000 lines, 1 chatter
  message; an undo adds 1 more message). Nothing is ever cleaned up; at a few
  imports a week this is small.
- Stored "before" values: check-in, check-out, auto-closed flag only. Nothing
  private beyond the clock times.
- Old imports: no batch, cannot be undone; the list says so only when such
  records exist.
- Uninstall: `pb_clock` and `pb_time_hub` depend on `pb_attendance_flow`;
  links are `ondelete='set null'`. Not exercised.

## Timings (400 DEMO people × December, local copy)

Seeded on `ts_s5c_base` with the parent code (400 people, 10,800 shifts,
10,232 clock records, 3,923 overtime requests), timed, upgraded to stage 5,
timed again. Another agent's test run shared the machine, so single runs
vary; three runs each.

| What | Parent code | Stage 5 |
|---|---|---|
| Import 2,000 rows (2 runs) | 90.0 s, 96.8 s (≈40,020 queries) | 101.3 s, 98.3 s (≈40,050 queries) — about +7 % on average |
| Hub summary, week | 0.75–1.12 s, 34–48 queries | 0.65–1.05 s, 34–48 queries (unchanged) |
| Strip, week | — | 0.75–0.84 s, 37–41 queries (after the page) |
| Strip, month | — | 2.9 s clean run; 11.8 s and 15.6 s while the machine was busy (55 queries each) |
| Undo preview, 2,000 records | — | 1.1 s, 17 queries |
| Undo, 2,000 records | — | 17.3 s, 883 queries |

The strip never holds the page back (it loads after the board), and when it
fails the strip simply does not show; the tabs keep working (code reading:
`time_hub.js` `_loadPath` catches the error). The month strip is the slowest
read on the screen because it runs the full Exceptions engine again for the
month; on a busy server it takes many seconds to appear.

Upgrade of the parent-code copy (with the seeded data) to stage 5: finished
normally, no ERROR lines, no new warnings about the new tables, rules or
fields (only the long-standing warnings every upgrade prints).

## Tests

Eight suites (`pb_attendance_flow`, `pb_clock`, `pb_time_hub`, `pb_close`,
`pb_hr_workforce`, `pb_attendance_policy`, `pb_ess_workforce`, `pb_mission`),
each on a fresh copy of `ts_s3_walk` upgraded to the code under test.

| Code | Tests | Failed | Errors |
|---|---|---|---|
| Parent `f37bfa109` | 709 | 15 | 6 |
| Stage 5 `7484fbb16` | 732 (+23: flow +15, clock +4, time hub +10 counted by the runner) | 15 | 6 |

The 21 failing names are **identical** before and after (none new, none
fixed), and match the builder's list: TestConnectorHttp ×5, TestDisableHttp
×2, TestT3bClockPages ×4, TestTimeoff2P5Ess ×1, TestWdgapQf3 ×2,
TestWdgapQf3Http ×1, TestWeekEntry ×5 (test_06, 11, 13, 17, 18),
TestWf2p6cAskAgainHttp ×1. All new stage 5 tests pass.

Gap in the new tests: no test pairs a punch file whose tap regroups another
day (F1), none picks a person for the strip (F2), none for overtime approved
before the import (F4).

## Chrome (local copy `ts_s5c_a`, HR officer, DEMO Walk Team)

- Imported a 4-row file (3 added, 1 unknown person): list, strip (25 → 28)
  and Timeline (Fri 18 Dec: 3 people) updated at once. Closed Fri 18 Dec →
  "This import cannot be undone: Fri 18 Dec is sent to payroll. Reopen it on
  the Close screen first." Reopened → undo → "Undone by … on Sun 20 Dec,
  06:01 AM · Removed 3 clock records."; strip back to 25.
- Keyboard: Enter on "Undo this import" opens the box, focus on "Keep it"
  (2 px ring); Escape closes it and focus returns to the Undo button; the
  refusal box takes focus on "OK".
- Strip on all five tabs; Exceptions step opens the Exceptions tab; Month on
  the Timeline moves the strip to 1–31 Dec; counts equal the board (7/7) except
  F2. Clicking with no access: steps are plain text.
- Vietnamese: strip, list, undo sentences translated (checked from the
  server's answers); dates "Th 2 14 thg 12", times "06:00 AM".
- Contrast (computed from the colours): muted strip text 4.8:1, current-step
  text 6+:1, Saved pill 5.0:1, refusal text about 5.3:1.
- Console: no errors.
- No "Odoo" in any new string, label or translation.

## What I did NOT check

- **Real 1280 px and 390 px windows.** The browser window could not be
  resized and pop-ups were blocked; I narrowed the page to 1,232 px and
  1,072 px instead (no truncation, no overflow) and read the phone rules from
  the style sheet. The 390 px layout was not seen.
- Part of the Chrome text after switching to Vietnamese was machine-translated
  by the browser itself; Vietnamese wording was therefore checked from the
  server's answers and one untranslated screenshot.
- An approved timesheet week (frozen) after an import — code reading only.
- Uninstall.
- Line manager / employee in Chrome (checked by server calls only).

## Databases

Created `ts_s5c_a`, `ts_s5c_t1`, `ts_s5c_base`, `ts_s5c_new`; all four
dropped with their file stores at the end. `ts_s5_walk` was only copied,
never changed. My walk server is stopped. No screenshots or test files were
kept (the test CSV was made inside the browser; local test passwords were
deleted). The local-only test passwords are not written here.
