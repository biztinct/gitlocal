# TIMESHEETS stage 4 — second independent check (after fix rounds 1 and 2)

Checked 20 Dec 2026 on branch `timesheets-s4` at `7709e5eba` (rebased onto `origin/19.1`
`af47adf77`), local system `~/odoo19`, against `origin/19.1` code exported with `git archive`
and loaded ahead of the worktree. My databases were `ts_s4c2_*` copies of `ts_s4_walk` /
`ts_s3_walk`, plus copies with 400 people seeded for December; all are dropped now.

## Verdict: **ship**

The first check's two blockers are gone:

- **One status, one count.** Every cell's status on every page agrees with the day sheet, the
  Exceptions tab and the Excel Status column; "N to fix" equals the Exceptions tab for any
  team, search or focus (0 differences over 12,400 person-days for 400 people × December).
- **Close.** The Close lens and its lesson are back to origin/19.1's words, byte for byte.

Every hours figure in every cell and total is identical to origin/19.1. The Full report is
identical cell by cell in English and Vietnamese. Access, the regression suites and the
upgrade are clean.

Nothing found blocks release. Every finding below can follow later. The most useful one
to pick up soon is F1, a portal rule.

## Findings, most serious first

### F1 — Portal "Request a fix" turns a mistyped clock-out into a 24-hour (or overnight) shift — can follow later
- **What I did.** On My Timesheet I signed in as an employee (DEMO Chi Le), opened the week of
  7 Dec, picked Wed 9 Dec and set clock in 09:00 AM and clock out 09:00 AM, then sent it.
- **What happened.** It was accepted and sent to the manager as
  "09:00 AM – 09:00 AM +1". That is a 24-hour shift: 02:00 UTC 9 Dec to 02:00 UTC 10 Dec.
  Any clock-out earlier than the clock-in is now treated as next day. So an AM/PM slip such
  as "08:00 AM → 05:00 AM" (meant 5 PM) becomes a 21-hour overnight request, and nobody is
  warned. The real night shift ("10:00 PM → 06:00 AM") saves correctly: 15:00 → 23:00 UTC
  on 7 Dec, shown "+1".
- **What should happen.**
  - Refuse identical times with one plain sentence.
  - Either refuse or ask "Did this shift end the next day?" when the shift would be longer
    than a sensible limit (for example 16 hours).
  - Or show the "+1" and the length before sending.
- **Where.** `pb_ess_workforce/models/ess_workforce.py:429`
  (`if ci and co and co <= ci: co += timedelta(days=1)`). No test covers equal times
  (`pb_ess_workforce/tests/test_s4_fix1_portal.py`).
- **Why not a blocker.** The request goes to a manager for approval, and the screen shows
  the "+1". **Confidence.** High (reproduced, saved record read back).

### F2 — With more than 400 rostered people and no team filter, "N to fix" is higher than the Exceptions tab — can follow later
- **What I did.** On the seeded copy (1,104 people), I compared the count call with the
  Exceptions tab (`get_control_data`) for each week of December, with no filter.
- **What happened.** For the week of 14 Dec the grid says **1,013 to fix** and the tab says
  **993**. Two other weeks: 1,066 vs 1,040, and 872 vs 845. The tab stops at the first 400
  people and says so ("Only the first 400 people are shown. Pick a department to see the
  rest."). The grid counts everyone. With a department or search that keeps the list under
  400, the two match exactly.
- **What should happen.** Either the strip says the tab shows only part of the list, or the
  tab's badge and the strip use the same people.
- **Where.** `pb_attendance_flow/models/attendance_cockpit.py:23, 112` (`_MAX_COHORT = 400`)
  against `pb_time_hub/models/time_grid.py` `get_period_counts`.
- **Who it affects.** Only companies with more than 400 rostered people in one view.
  **Confidence.** High.

### F3 — If the count call fails, the strip shows "… to fix" for good — can follow later
- **What I did.** In Chrome (1440, English) I made `get_period_counts` return an error.
- **What happened.**
  - The grid loaded.
  - The strip kept "… to fix" with `aria-busy="true"` forever.
  - No message appeared and there was no retry.
  - The day tiles on Timeline stay without their "to fix" numbers.
- **What should happen.** Hide the count or show "Could not count — try again".
- **Where.** `pb_time_hub/static/src/js/time_review.js:150`
  (`catch { counts = null; }`). **Confidence.** High.

### F4 — The count can be stale after another tab changes a day, until the period or filter changes — can follow later
- **What I did.** Two tabs on the walk week (team filter). In tab 2 I marked DEMO Giang Vo
  absent on Thu 17 Dec. In tab 1 I turned to the next page and back.
- **What happened.** Tab 1 now showed Giang's 17th as "Absent" with no Fix chip: 5 chips on
  page 1, and the server count was 5. The strip still said **6 to fix**, because a page turn
  reuses the last count by design. Changing a filter, the period, the focus or the search
  re-asks and fixes it.
- **Not stale (tested):**
  - filter then page;
  - quick filter and page;
  - quick Month → Next → Previous;
  - a slow count for an old filter arriving after a new filter (ignored correctly);
  - a slow count, then a page turn.
- **What should happen.** Re-ask on a page turn in the background, or drop the cached count
  after a short time.
- **Where.** `pb_time_hub/static/src/js/time_review.js:144-148`.
- **Confidence.** High. Low impact: one user in one tab never sees this, because the
  day sheet and the Exceptions tab reload.

### F5 — "N to fix" counts problems, not days: it can be a little above the number of Fix chips — can follow later
- **What happened.** For 400 people × December: **2,934 to fix**, but **2,931** cells with a
  Fix chip. For the 1,104-person week: 1,013 vs 1,010. On 3 days, one person had two
  problems on one day, for example two shifts or a missing clock-out row. The count always
  equals the Exceptions tab's rows, which is what the user goes to fix, so it is consistent
  with the tab. The brief asks for "sum over all cells", and by that test it is off by 3 in
  2,934.
- **What should happen.** Nothing urgent. A chip could read "Fix 2" on such a day.
- **Where.** `pb.attendance.exception.engine._get_exceptions` (one row per shift plus a
  missing-clock-out row). **Confidence.** High.

### F6 — The query ceiling test would not catch the slowdown it was written for — can follow later
- `pb_time_hub/tests/test_fix_round2.py:25-26, 128` caps one week of 105 people at
  55 / 26 reads.
- The fix-round-1 slowdown was CPU time: the engine ran for every person, which added
  few reads. So a return of that bug would pass this test.
- My measurements: 400 people × month, page 1 = **50 reads**. Everyone (1,104 people) = **67**,
  which is above the 55 ceiling, but the test only covers a week.
- The test that reads do not grow per person (`test_hours_grid.py`, 4 vs 24 people) is
  useful.
- **Should.** Add a test that statuses are worked out only for the page's people. For
  example, count the calls to `_day_state` or `_status_inputs` and check they stay at most
  (page size × days).
- **Confidence.** High.

### F7 — Portal at phone width: the Fix column is cut off and needs a sideways scroll — can follow later
- **What I saw.** At 390 px (English and Vietnamese), the week table's Fix column is cut at
  the right edge: "Đã Gửi 10:00 PM…", "Submitted", "Draft", "Request a fix". The table
  scrolls sideways inside its card (485–490 px in a 358 px box). Each date wraps to four
  lines in Vietnamese ("Th 2 / 7 thg / 12"). The page itself does not overflow, and nothing
  is lost.
- **Should.** Put the fix status and times under the date row on a phone, or drop the
  "Scheduled" column there.
- **Where.** `pb_ess_workforce/views/portal_templates.xml` (the week table). Stage 4 added
  the times line, which makes the column wider. **Confidence.** High (screenshot reviewed,
  then deleted).

### F8 — After a Fix chip, a page reload opens the person drawer over the grid — can follow later
- **What happened.** When I came back to the Hours grid by browser reload, the person drawer
  was already open over the grid and blocked clicks until Escape. I saw this in every walk.
  It is stage 3 behaviour (the drawer is remembered in the URL); the builder noted it.
- **Confidence.** High.

### F9 — Small wording points — can follow later
- **Mixed words for people.** The strip says "9 people", but the pager says "of 9 employees",
  the footer says "All matching employees" and the column head is "Person"
  (`pb_time_hub/static/src/xml/time_review.xml:27, 105, 116`).
- **Old wording (not from stage 4):**
  - The Vietnamese refusal for non-HR users, "Trung tâm Thời gian được giới hạn cho các
    nhân viên tham dự.", is old wording.
  - The portal shows "0.0" (not "0,0") in the Difference column in Vietnamese.
  - "Đã Gửi" has a capital G.
- **Close lesson (unchanged and identical to origin/19.1).** It does not say that night
  requests are counted.

### F10 — Against the mock-up: calmer, but not as calm as the mock-up — can follow later (owner choice)
- **Better than at the first check:**
  - The 37-word note above the buttons is gone.
  - Overtime is a tag ("OT 5" / "Làm thêm 5") with no "+".
  - Fix chips replace dots.
  - Clock times can be switched off, and rows drop from about 70 px to 40–52 px.
  - At 1440 px the "Show" buttons fit on one line in English and Vietnamese. They take two
    lines at 1280 px in Vietnamese and four or five at 390 px, with no clipping or page
    overflow.
- **Still different from the mock-up:**
  - Clock times are ON by default, where the mock-up has them off.
  - There is no hours bar under the number.
  - Long leave and holiday names are cut in the cell (the full name is in the hover text).
- **My judgement.** "Less chaos, less to read" is met for the grid. Turning clock times off
  by default would bring it to the mock-up.

## What passed (with what I did)

### 1. One status, one count
I compared the status of every cell on every page against the day sheet, the Exceptions
tab (`get_control_data`, week by week) and the Excel Status column:

| What I covered | Differences |
|---|---|
| Walk week, month and fortnight: everyone, team, search, focus (entries / review / over the limit), each "Show" choice | 0 |
| 400 × December: 12,400 person-days (person mode) | 0 |
| Week of 14 Dec: 2,400 rows (day mode) | 0 |
| Excel Status column: 6,880 rows | 0 |

- "N to fix" from the count call equals the Exceptions tab, with or without its badge, apart
  from F2 and F5.
- In Excel's To fix column, Everyone equals the sum of people equals the count (2,934).
- In the walk, 6 to fix = 6 Fix chips = Exceptions badge 6, in English and Vietnamese, at
  1440, 1280 and 390 px.
- While the count loads, the strip shows "… to fix" with `aria-busy`. The grid shows first,
  in 0.7–0.8 s.

### 2. Numbers unchanged
origin/19.1 vs this code, every measure of every cell and every total: **0 differences** in
each of these:
- walk week team;
- walk month team;
- week, all people (1,104 on the seeded copy);
- fortnight with a search;
- 400 people × December, month and week.

The Full report is identical cell by cell in English and Vietnamese, with the same file
name:
- 9 sheets;
- 1,709 to 320,139 cells per case.

### 3. Close
`pb_mission` Close screen and lesson are byte-identical to origin/19.1:
- "Regular hours / Overtime / Bonus hours";
- no "Overtime approved".

### 4. Overall
- Main number = clocked hours, with overtime as a tag and no "+" in any cell (checked by
  script on every cell).
- The Clock times switch works off and on, and the choice is saved per user.
- The Fix chip, pressed with the keyboard (Enter), opens Exceptions on that person and day
  ("Only DEMO An Nguyen | Only Mon 14 Dec").
- Once cleared, the day filter stays cleared after going to Hours grid → Exceptions and to
  Timeline → Exceptions (first check F3 fixed).

### 5. Hours your way
- Row totals = sum of the shown cells, in both styles, for Overall, single measures and all
  six together.
- Checked on screen, on the day sheet and in Excel.
- No "-0" anywhere.

Vietnamese follows the user's language, even with an English browser:

| Place | Shown |
|---|---|
| Screen, decimal style | "8,5", "215,73" |
| Screen, time style | "8 g 30 ph" |
| Excel banner | "Số giờ viết dạng 8,5" |
| Excel cells | real numbers and durations with the format `[h] "g" m "ph"` |

### 6. Portal "Request a fix" (1440 Vietnamese, 1440 and 390 English)
**Saving:**
- The night shift saves the right UTC moments (F1 is the only gap).
- Three tries on a locked day, and one on a locked day of 2025, left nothing saved. The
  record ids were used, then rolled back.
- A tampered day gets one plain sentence ("Hãy chọn ngày bạn muốn điều chỉnh.").
- A future day gets one sentence.
- A request with no times saves as Draft.
- Own days only. The employee is forced by the server; I also tried this by RPC (see 8).

**Lock message dates:**
- "Th 3 8 thg 12" (this year, no year shown);
- "Th 4 17 thg 12 2025" (another year).

**Contrast:**

| Item | Ratio |
|---|---|
| Draft badge | **6.27** |
| Submitted badge | 17.26 |
| Fix times | 6.60 |
| "Request a fix" link | 6.84 |

The page title is "My Timesheet (ESS) | Payobook" and "Odoo" appears nowhere.

### 7. Speed (same machine, origin/19.1 vs this code, 400 people)
These were measured one after the other, warm. The machine was not quiet (load about 9,
another agent busy), so treat ±0.5 s as noise.

| Call | origin/19.1 | This code |
|---|---|---|
| Hours grid, month, page 1 | 3.8–4.1 s / 23 reads | 4.0–4.8 s / 50 reads |
| Hours grid, month, page 4 | 3.6–3.9 s / 23 | 3.9–4.0 s / 44 |
| Hours grid, week | 1.5–1.6 s / 22 | 1.6–1.7 s / 39 |
| Hours grid, month, everyone (1,104), page 1 | 4.4–4.9 s / 42 | 4.4–4.5 s / 67 |
| "N to fix" count, month (after the grid shows) | — | 2.2 s / 44 |
| "N to fix" count, week | — | 0.9–1.3 s / 26 |
| "N to fix" count, month, focus "Needs review" | — | 4.8 s / 48 |
| Download Excel, month | — (new) | 6.7 s / 56 |
| Download Excel, week | — (new) | 2.8–2.9 s / 39 |
| Full report, month | 11.7–14.1 s / 40 | 10.8–11.5 s / 40 |

- The grid itself is now about as fast as origin/19.1. The fix-round-1 slowdown (6+ s) is
  gone.
- The extra reads are fixed per call, not per person.
- The whole-period count arrives about 2 s after the grid for a 400-person month. With the
  "Needs review" focus it takes about 5 s.
- For the ceiling test, see F6.

### 8. Access by RPC
**Refused:**
- A line manager, an employee and a portal user are refused every `pb.time.review` call and
  `pb.time.hub.get_hub_summary`. The calls tried were `get_period`, `get_period_counts`,
  `get_day`, `export_view`, `export_period` and `save_prefs`.
- Private methods are refused remotely: `_prefs`, `_clean_prefs`, `_grid_words`, the
  engine's `_get_exceptions` and `_fix_times`.
- The count call refuses a period longer than 31 days.
- **Not from stage 4.** `pb.attendance.flow.get_control_data` (the Exceptions tab) answers a
  line manager with their own team's 6 rows. It answers the employee with 0 rows and refuses
  the portal user. This is the existing manager design, unchanged by stage 4.

**Other company's HR officer:**
- Sees 0 people for company 1 and only their own company (4 people).
- A smuggled `allowed_company_ids=[1]` is refused.

**Saved choices (`save_prefs`):**
- A smuggled `user_id` or login is ignored.
- Writing another user's settings row is refused, and so is moving your own row to another
  user.
- A portal user has no settings access.
- A garbage `pb_ts_grid_show` value is cleaned back to Overall.

### 9. Regression and upgrade
Suites of the 9 modules:

| Code | Tests | Failed | Errors |
|---|---|---|---|
| origin/19.1 | 696 | 31 | 10 |
| This code | 724 (+28 new, all pass) | 31 | 9 |

**Names that differ:**
- Only `TestP8Badges.test_the_cockpit_renders_the_badge_behind_a_presence_guard`, an error
  on origin/19.1 only.
- The cause is my partial export of origin/19.1 (FileNotFoundError for a `pb_schedule` file
  outside the 9 modules), not product code.

**Same names fail on both:**

| Module | Failing tests |
|---|---|
| `pb_me_portal` and portal pages | TestEmployeeLoginPages ×10, TestMeHome / Cards / Page / Source, TestMyRequestsPage ×3, TestPortalOnlyDoors, TestPbMePortal, TestTimeoff2P5Ess, TestWdgapQf3 / Qf3Http, TestWf2p6cAskAgainHttp. Most land on the privacy-notice door page instead of the expected page. |
| `pb_hr_workforce` | TestWeekEntry ×5, TestT3bClockPages ×4, TestP3aEmbeddability ×2 |
| `pb_wf_kit` | TestP8Adversarial ×1 |

**The builder's claim is confirmed:**
`TestP8Adversarial.test_ack_week_only_touches_my_own_shifts` fails on both (0 != 1). It is
the Sunday-date effect.

**Upgrade.** A copy of `ts_s3_walk` upgraded the 7 changed modules from origin/19.1 code to
this code:
- 0 errors;
- the same 1,456 warnings, where only memory addresses differ;
- 143 s, against 134 s for origin/19.1 code on the same copy, on a busy machine.

### 10. Chrome (headless Chrome, 1440 / 1280 / 390, English and Vietnamese)
**Hours grid screens:**
- HR officer views checked: Hours grid, Timeline, day sheet ("OT 5 h" tag), Exceptions and
  the employee portal.
- No page overflow at any width; no clipped text found by script.
- No browser console errors on the Hours grid. On the portal the only 500s are the walk
  copy's missing logo and favicon.
- The empty state "Nobody to show — Change the period or the filters above." appears.
- Loading: the strip and buttons are disabled with `aria-busy`.
- Error: "The hours could not be loaded — Could not load attendance. Please try again." and
  a Try again button.

**Text and contrast:**
- Dates are like "Mon 14 Dec"; times are like "07:25 AM"; no ISO dates or 24-hour times in
  the page text.
- All text is at least 4.5:1. The lowest is the leave tag at 4.73; then the Fix chip 6.64,
  "to fix" 7.82, OT tag 7.58 and day-sheet OT tag 7.58.

**Excel downloads (English and Vietnamese):**
- Figures match the screen: 9 h 10 min = 33,000 s, OT 5 h.
- Status matches the cells.
- Sheet names and headings are translated.

**White-label:** no "Odoo" in any user-visible text, attribute, Excel cell, Excel property
or translation in the diff. `_errorText` also hides server messages that contain "odoo".

**Keyboard:**
- Every control reached by Tab showed a 1–3 px ring, except the filter search box and the
  date scroll slider. Both are older shared parts, not stage 4.
- The Fix chip has a `:focus-visible` ring in CSS (`time_review.scss:114`) and opens with
  Enter.

## Not checked

- **Tab focus ring on the Fix chip.** I did not see it by pressing Tab: my Tab walk stopped
  after 24 stops, before the grid. I checked the CSS and the Enter key instead.
- **Show combinations.** Not all of them: I checked Overall, each single measure, all six
  together, and clock times on and off, in both hours styles. I did not check every
  two-, three- or four-measure mix.
- **Full report download in Chrome in Vietnamese.** My script's button selector was
  English-only. The Vietnamese Full report was compared cell by cell by RPC instead.
- **Real devices and browsers.** No real phone and no Safari or Firefox; only headless
  Chrome at 390 px.
- **Live data.** No live or tenant databases; no server. Speed was measured on a busy
  laptop, not the server.
- **First-check F7 (the "Edited" mark).** Not re-checked.
- **Line manager in the browser.** The line manager and the other company's HR officer were
  checked only by RPC.
- **Leave and holiday names.** Long names cut in cells are noted from the first check; I did
  not measure them again.

## Databases

- Dropped, with their file stores:
  - `ts_s4c2_b0`, `ts_s4c2_up`, `ts_s4c2_tb`, `ts_s4c2_tn`;
  - `ts_s4c2_walk`, `ts_s4c2_old`, `ts_s4c2_speed`, `ts_s4c2_speedold`.
- `ts_s4_walk` was only copied, never changed, and is kept. `ts_s5*` was not touched.
- All screenshots and downloads from this check are deleted. My test local server (port
  8981) is stopped.
