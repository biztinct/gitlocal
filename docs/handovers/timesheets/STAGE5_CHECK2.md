# TIMESHEETS stage 5 (merged onto stage 4): second independent check

Branch `timesheets-s5`: 21cb59ea9 (stage 5) and 15701a8ea (brief), on base 232be6a58.
origin/19.1 (e98a85bcd) differs from the base only in `docs/deploy/PENDING.md`.
The check ran on 20 Dec 2026 (a Sunday), on the local copy, against my own `ts_s5c2_*` copies of `ts_s5_walk` / `ts_s4_walk`.
The walk databases were never changed. No product code was changed.

## Verdict: FIX FIRST

There is one real data-loss path in "Undo the last import". It happens when **two punch files reach the
same person before the pairing has run for the first file's punches**. Undoing the second file then also deletes the first
file's clock records. The first file's punches stay marked "paired" with nothing behind them, nothing rebuilds them, and
the first file can no longer be undone. Everything else I tried held up:
- 13 other undo scenarios restored every record exactly.
- Pay-state refusals are correct.
- RPC access is closed.
- The strip, the grid and the Exceptions tab agree in 64 of 66 count combinations.
- Stage 4 figures and Excel files are unchanged.
- The test suites match old code.
- Upgrade and import speed are unchanged.

A second, smaller count issue: the strip shows a different "to fix" number on the Exceptions tab than on the Hours grid
in a company with more than 400 people on shifts. I list it as a blocker because "one count everywhere" is the stage's
stated promise and the fix is small. The owner can downgrade it.

---

## Findings (most serious first)

### F1. Undo of a second punch file deletes the first file's worked days. BLOCKS RELEASE

**What I did.** On a copy of the branch database, in a rolled-back transaction, with full before/after snapshots of
`hr_attendance`, `pb_clock_punch`, overtime, corrections and the import lines:

| Case | Steps | Result |
|---|---|---|
| S5 | File A (Mon 08:00 / 17:00, person X) uploaded. File B (Tue 08:00 / 17:00, same person) uploaded before pairing ran. One pairing run (the scheduled job). Undo B. | Preview said "Removes 2 clock records. Removes 2 punches." The undo removed **Monday's record from file A as well as Tuesday's**. |
| S5c | A's punches waited as "unknown number". HR set the person's clock number. File B uploaded. One pairing run. Undo B. | A's day lost the same way. |
| S5d | Two door machines on the same day: A has the 08:00 in, B has the 17:00 out. One pairing run. Undo B. | The **whole day** was lost, including A's clock-in. |
| S5b | Same as S5 but different people in A and B. | Correct. |

After S5, S5c and S5d:
- A's punches are still marked `paired` with `attendance_id` empty.
- A second pairing run does not rebuild them, because they are no longer "active" punches.
- File A then refuses to undo ("Only the latest import can be undone.").
- There is no screen path to get the day back except entering it by hand.

**What should happen.** Undoing B removes only what B brought. A's Monday stays, or is rebuilt from A's punches. In
S5d, A's 08:00 punch goes back to waiting or open, and the day becomes an open record with no clock-out.

**Cause.**
- `pb_clock/models/clock_pairing.py:364-366` with `_import_batches` at `:568-576` take **every** punch that is `matched` in this
  run's person-window and attach the whole recompute to all of their imports.
- `_note_created` (`pb_attendance_flow/models/attendance_import_batch.py:165-188`, called from
  `clock_pairing.py:611`) therefore writes the same "created" line onto both A and B.
- Undo of B deletes every "created" record on B without checking whether punches from another import still support it.
  It also never resets those other imports' punches (`pb_clock/models/import_batch.py:102-115, 145-167`).
- The "only the latest" rule then locks A out.

**How likely.** It needs two uploads inside one pairing cycle, or an unknown-number fix followed by another upload before the
job runs. Both are ordinary office habits ("upload Monday's file, then Tuesday's"). **Confidence: high.** Reproduced three
ways. Scripts: `undo1.py` S5 and `undo3.py` S5c/S5d, in the checker scratch folder.

**Suggested direction (not a fix).** Several approaches would work:
- Note a pairing result only on the import(s) whose punches *the result actually uses*.
- Or on undo, refuse ("another import's punches share these days; undo that one too / instead") when a created record is also
  noted on another import.
- Or on undo, put the other import's punches back to `matched` without a record and re-pair.

The simplest safe one is the refusal.

### F2. Strip "to fix" number changes between tabs above 400 people. BLOCKS RELEASE (small fix; owner may downgrade)

**What I did.** I seeded 400 extra people on shifts (1,104 in the company, 408 with published shifts in the week). With
no department and no person chosen, for the week 14–20 Dec:

| Where | Number |
|---|---|
| Hours grid "N to fix" and the strip above it | 1,011 |
| Exceptions tab badge, list, and the strip on that tab | 991 |

The Exceptions tab caps the people at 400 (`_MAX_COHORT`). The 8 people with the highest ids are dropped. The tab itself
shows "Only the first 400 people are shown. Pick a department to see the rest.", but the **strip** on that tab shows 991
with no hint that it is partial. If the 400 shown people are all fixed, the strip on the Exceptions tab would say
"Exceptions fixed ✓ / All fixed" while the Hours grid says some are still to fix. That is the payroll-path signal giving a
wrong green tick.

**What should happen.** The strip counts the whole cohort (no cap: it only counts, it does not list), or it shows that the
number is partial.

**Where.** `pb_time_hub/models/payroll_path.py:150-153` drops the third return value (`truncated`) of
`_open_exceptions`. The cap is in `pb_attendance_flow/models/attendance_cockpit.py:119-125`.

**Confidence:** high for the numbers. The "All fixed" tick is inferred from the code path, not seen on screen.

### F3. The strip shows a stale number for a moment after a tab switch. CAN FOLLOW LATER

**What I did (Chrome).**
1. On the Hours grid, searched "Khanh". The strip said 1 to fix.
2. On the Exceptions tab, fixed Khanh's day.
3. Went back to the Hours grid. The strip showed the old "1 to fix" while the grid said "… to fix".
4. When the grid's count arrived, the strip corrected itself to "All fixed" / "0 to fix".

**Cause.** `setLens` → `_loadPath` reuses the old `state.range.fix` (`pb_time_hub/static/src/js/time_hub.js`, `pathRange` /
`setLens`).

**Should.** Clear the handed-over number when the lens changes, and show "–" until the new count arrives. Confidence: high.

### F4. "Needs a look" hides people who still have something to fix. CAN FOLLOW LATER (already in stage 4, not new)

**What I saw.** With Show = "Needs a look":
- Walk team, week: the strip and grid say **3** to fix. With Show = "Everyone", they say **4**.
- Whole company: 412 against 1,011.

Giang Vo still has an open "late arrival" (15 Dec) but is not in the "Needs a look" list. The reason is that list picks
people from the hours' own issues (`pb_time_hub/models/time_review.py:330-332`), not from the exception list.

The strip faithfully follows the grid, so the numbers agree on that screen. But the choice called "Needs a look" hides
people with open items. The same split exists on origin/19.1 (old dump: 1,013 against 415), so it is not a stage 5
regression. Confidence: high.

### F5. Undo restores records without their messages and followers. CAN FOLLOW LATER

In every restore case (S1, S3, S7, S9, S10, S12), the revived `hr.attendance` matches field for field, but its chatter
messages and followers are gone. For example, the Thursday machine record lost its "created" message and its one
follower. The record and pay data are complete. Only the history trail is lost. Confidence: high.

### F6. "Pay must be calculated again" appears for any draft payslip. CAN FOLLOW LATER

The line `Pay for <month> must be calculated again.` (`attendance_import_batch.py:692`) appears for any draft payslip
covering the days. That includes one never computed, or one whose structure does not use clock hours. It is over-cautious,
not wrong. Confidence: medium.

### F7. Small screen points after an undo. CAN FOLLOW LATER

- After "Yes, undo it", keyboard focus drops to the page body.
- The import's Done panel still says "3 clock records added" after it was undone.
- The footer `Only the latest import can be undone, and only until its days are sent to payroll.`
  (`pb_attendance_flow/static/src/xml/pb_attendance_flow.xml:1007`) does not mention the closed-day refusal ("…is closed.
  Reopen it on the Close screen first.").
- On the Hours grid with a search, the strip and grid say 1, while the Exceptions tab badge in the same header says 5.
  This is by design (the badge follows the shared filters) but it shows two numbers on one screen.

### F8. Minor note on forged ids

The forged id `'41'` (a string) is accepted as id 41. This is harmless: the same checks apply. Every other forged id gives
"This import no longer exists."

---

## What held up (evidence)

### 1–2. Undo never loses a day and never undoes the wrong thing (apart from F1)

All cases ran in rolled-back transactions on the branch database, comparing full snapshots before the import and after the
undo.

| Case | Result |
|---|---|
| S1, the first checker's case, no hand fix | Identical (except F5) |
| S1 with a Friday hand fix after the import | Only the kept, hand-fixed Friday differs, as designed |
| S3 midnight merge (a Tue 18:00 tap joins a Wed 01–05 record) | Identical |
| S3b night shift extended by the import | Identical |
| S4 pairing done later by the scheduled job | Identical |
| S6 second import changes a record from the first | Identical; the first then refuses ("Only the latest…") |
| S7 second import deletes the first import's record | Identical; the first import's line is re-linked |
| S8 overtime approved before the import | Identical |
| S8b overtime approved after the import | Kept and counted |
| S9 a hand-edited record deleted by the pairing | Revived with the hand-edited values |
| S10 an open day auto-closed by the import | Reopened, identical |
| S11 unknown clock number mapped later | Identical |
| S12 the employee's "last clock record" | Restored |

**2,000-row attendance file** (400 people × 5 days):
- Undo preview 1.1–1.2 s.
- Undo 14.5–16.5 s and 479 queries.
- "Removed 2,000 clock records."

### 3. Pay states (undo2.py)

| Payslip state for the day | Result |
|---|---|
| Draft | Allowed, plus "Pay for Nov must be calculated again." |
| Waiting, level 1, level 2, done | Refused: "Pay for Tue 10 Nov is already confirmed or paid. This import cannot be undone here." |
| Cancelled | Allowed, no extra line |
| Closed day, no payslip | "…Tue 10 Nov is closed. Reopen it on the Close screen first." |
| Closed day + draft payslip | "…is sent to payroll" |
| Closed day + cancelled payslip | "…is closed" |

Stale pay after undo:
- The strip went from "1 payslip" to "1 to calculate again".
- Approving the payslip is refused: "Clock hours changed after these payslips were computed… Recompute before approving."

### 4. One count everywhere (counts.py; 66 combinations; 64 equal, the other 2 are F2)

Coverage:
- Periods: week, previous week, fortnight, month.
- Filters: none, walk team, the 400-person team, both teams, search "Khanh", search "Speed 01".
- Show: everyone, needs a look, with entries, over the limit.
- What was compared: `get_period_counts` = strip = grid "N to fix" in every case, and the per-day counts matched in every case.
- People and pages: grid pages walked to the end (1,104 rows, pages of 100).
- Shared tabs (department / person): badge = list = strip in every case.

Forged handed-over numbers by RPC:
- `{'n': 999}` → "999 to fix"; `{'n': 0}` → "All fixed". They are echoed only to the caller's own screen.
- Another company's department, person or company gives empty numbers.
- Forged `allowed_company_ids` gives AccessError.

The count-failure "–": I saw this only in the code (`_path_known`). I did not force it in Chrome.

Chrome walk (branch copy, HR officer `demo_walk_hr`):
- At the start: strip = grid = badge = 6.
- Imported a 3-row file: strip 30 → 33. Undo brought it back to 30.
- Fixing Giang Vo: strip and badge 6 → 5, grid 5.
- Tab switches stayed consistent apart from F3.

### 5. Strip steps

Checked:
- Clock records in.
- Exceptions fixed.
- Overtime approved.
- Period closed.
- Sent to payroll, with the draft / stale payslip wording above.
- The manager-only step shows as "Only for managers" in Vietnamese ("Chỉ dành cho quản lý").

### 6. Stage 4 still intact (stage4.py, old code on `ts_s5c2_old` vs branch on `ts_s5c2_new`, same seed)

What was compared:
- Grid cells, totals and calendar.
- Counts.
- Both Excel files (view and full report).
- The day sheet.
- For walk team, 400-person team and everyone × week and month × everyone and needs a look.

There were 364 differences. **Every one traces to the four days I changed by hand in Chrome on the branch copy**: Giang Vo
and Khanh Bui on Thu 17 Dec, and An Nguyen and Binh Tran on Sat 19 Dec. The "needs a look" calendar shifts on 14–16 Dec
come from those two people leaving that list. There are **no** differences elsewhere.

Speed (both runs at the same time on a busy machine, so take them roughly):

| Measure | Old | New |
|---|---|---|
| Grid week, everyone (1,101 people), first page / all pages | 5.6 / 63.2 s | 5.7 / 63.9 s |
| Week, 400-person team, all pages | 15.2 s | 15.5 s |
| Excel full report (400 people) | 8.2 s | 8.2 s |
| Excel view (400 people) | 5.2 s | 5.3 s |
| Strip, week (new code only) | n/a | 0.6 s |
| Strip, month (new code only) | n/a | 1.5 s |

One run, "month | 400 people | first page", took 1,210 s on **both** codes, and "Excel view" took 266 s on both. That
points to machine load or a lock during that one call, not to the code. A re-run was not done.

### 7. Access by RPC (undo2.py)

| Caller | Result |
|---|---|
| Line manager, employee | Empty import list; undo refused with the officer sentence; hub methods give AccessError; the new models cannot be read |
| Another company's HR officer | Empty list, refused, reads return 0, strip shows nothing for my company |
| Portal user | AccessError everywhere |
| Superuser, `sudo()`, `with_user(HR).sudo()` | Refused: "…a person who is signed in." |

### 8. Suites, upgrade and import

**Suites.** Nine modules, old code vs branch, separate copies. Both runs report **35 failed, 10 errors**:

| | Old code | Branch |
|---|---|---|
| Tests | 825 | 862 (+37 new) |
| Failing or erroring test names | 45 | 45, **the same set** |

The failing names are all page / HTTP / login-page tests already failing on old code: TestConnectorHttp,
TestEmployeeLoginPages, TestMeHome*, TestT3bClockPages, TestWeekEntry, TestWdgapQf3*, and others. They also include the Sunday-only
`TestP8Adversarial.test_ack_week_only_touches_my_own_shifts`. All 37 new tests pass.

**Upgrade.** origin/19.1 code → branch on a copy took 143 s. A same-code re-upgrade baseline took 138 s. There were no ERROR lines, and the
warnings were identical after normalising names.

**2,000-row attendance import** (run twice each, both databases at the same time):

| Code | Import times | Queries |
|---|---|---|
| Old | 107 s, 110 s | about 44,020 |
| Branch | 110 s, 114 s | about 44,050 |

That is about 3% slower and within noise.

### 9. Chrome

- Keyboard:
  - Enter on Undo opens the confirm with focus on "Keep it".
  - Tab moves to "Yes, undo it", which has a visible 2 px outline.
  - Enter undoes, with the toast "Import undone. Removed 3 clock records.".
  - The closed-day refusal dialog opens with focus on OK.
- Contrast:
  - Strip muted text 4.76:1.
  - Labels 17:1.
  - Done tick icon 4.36:1 (an icon, so 3:1 applies).
- Vietnamese (from the server's answers):
  - Strip "Đã có giờ chấm công / 32 bản ghi", "6 cần sửa".
  - Dates "CN 20 thg 12".
  - The refusal is translated.
- No "Odoo" in any new user-visible string (checked over the whole diff).
- Console after a fresh reload: no errors or warnings, only the existing developer debug lines.

---

## What I did NOT check

- Real 1280 px and 390 px widths. The Chrome window would not resize (stuck at 1556 px effective), and frames and popups
  were blocked. I read the responsive CSS only.
- The pay-run screen's own "needs recalculating" signal after an undo. I saw only the strip and the approval refusal.
- Two people undoing or importing at the same moment.
- Uninstalling the modules.
- The count-failure "–" forced on screen. I saw it in the code only.
- A clean re-run of the two 1,210 s and 266 s outliers.
- The Vietnamese screen as a whole. Chrome's own page translation interfered, so I checked the server's Vietnamese answers instead.

## Databases

Created and dropped at the end:
- `ts_s5c2_old`
- `ts_s5c2_new`
- `ts_s5c2_old2`
- `ts_s5c2_told`
- `ts_s5c2_tnew`

Their filestores were dropped too. `ts_s4_walk` and `ts_s5_walk` were only copied. Test file and screenshots: none kept.
