# Timesheets stage 3 — independent check

Checker: independent agent, 19 Dec 2026. Code checked: the uncommitted stage 3
work in `gitlocal-timesheets-s3` (48 changed files, +1,331 / −253, plus the new
day view files). HEAD `a553d2281` is an ancestor of `origin/19.1`; none of the
31 later commits on `origin/19.1` touch the ten modules below, so "base" here is
the same as `origin/19.1` for these modules.

## Verdict: **fix first**

The work is careful. Hours, days, exceptions and pay facts did not move at all
on three months of mixed-zone test data. Access is tight, keyboard use is good,
English screens are in one clean format, and no "Odoo" appears anywhere. Tests
fail exactly the same 23 names before and after.

Two things should be settled before release:

1. **Shown times now follow each person's own zone. The system can change that
   zone without anyone meaning to.** This is a known behaviour of the system
   underneath, but stage 3 makes it drive every Timesheets time, the Excel file,
   the week entry form and file import. On the test data, 9 of 19 people had
   their own zone different from their work schedule. For them, shown times
   moved on 266 of 712 person-days, by 4 to 11 hours. One wrong zone gives a
   whole team "wrong" clock times on every screen and in the file sent to
   payroll staff. Count the live cases (read-only) and decide on a guard first.
2. **The Excel file may drop raw clock taps** for a person whose own zone
   differs from their pay rule's zone (code reading, not exercised).

Everything else is small and can follow in a later fix.

---

## Findings — new faults (stage 3)

### N1. Person's own zone now drives every shown time; the system overwrites it silently — HIGH

- **What I did.** Built 19 DEMO people on a copy of `or8_walk` with base code,
  with every zone mix: Ho Chi Minh City person on HCM schedule (×4, including
  night and early shifts), Jakarta (×2), Singapore, Sydney person on Jakarta
  schedule (×5), Sydney person on UTC schedule (×2, one night), UTC/UTC (×2),
  UTC person on the HCM schedule (×3: day, night, early). 700 shifts, 673
  clock records, 85 overtime requests, 14 Sep – 13 Dec 2026, across the
  Sydney daylight-saving start (4 Oct). Compared base code with new code on the
  same data, then tried the standard ways a person's zone gets set, inside a
  shell on my copy (rolled back).
- **What happened.**
  - Hours (all six measures), issues, waiting flags: **0 changes** on 712
    person-days. Exceptions 44 vs 44, 0 field changes. Clock pay facts for
    three months identical. Weekly entry grid identical.
  - Shown clock times changed on **266 / 712 person-days** — all of them, and
    only, for the 9 people whose own zone ≠ schedule zone. UTC person on HCM
    schedule: −7 h (roster 08:00 AM, punch now shows 12:56 AM). Sydney on
    Jakarta: +4 h. Sydney on UTC: +10/+11 h. Matching-zone people: 0 changes.
  - Export: 76 rows changed punch cells and out-date. Night shifts of a Sydney
    person on a UTC schedule now read correctly (10:02 PM – 06:21 AM (+1),
    matching the roster). A UTC person on the HCM schedule now reads 12:52 AM
    against an 08:00 AM roster.
  - Daylight saving: zone words GMT+10 → GMT+11 from 5 Oct, correct.
  - When the system changes an employee's own zone (all standard behaviour,
    confirmed in a shell):
    a. creating a login while the creator's browser is in Sydney gives the
       login Sydney zone; linking it to the employee copies Sydney to the
       employee (a Vietnam employee became Sydney);
    b. linking any login that has a zone copies it to the employee;
    c. the person later changing the zone in their preferences changes the
       employee's zone;
    d. at sign-in, if the login has no zone yet **or has never signed in**, the
       browser's zone is saved to the login and copied to the employee.
  - A person cannot have "no zone" (the field is required), so the
    "no-zone person" case falls back only through the company work schedule
    when that is empty; checked, UTC is used.
  - Demo data shows the pattern: every Sydney-zoned employee on the base demo
    has a login, consistent with the zone having come from a login.
- **Does stage 3 make it worse?** Yes. Before, display, export, week entry
  defaults (08:00) and file import used the **work schedule** zone first. Day
  counting, roster and exceptions already used the person's zone, so those do
  not get worse. Now the shown times, the Excel file, the composer and import
  all follow the person's zone too. The likely trigger for this business: an
  owner or HR person in Sydney creating logins for Vietnam staff, or signing
  in as them the first time. The builder's "7 person-days on one demo person"
  is true for their data; the real size depends on how many live people have
  this mismatch.
- **What should happen.** Before release: a read-only count on each live
  database of active employees whose own zone ≠ their work schedule zone (and
  ≠ company schedule zone). Then a decision: fix those records, and/or stop
  the sign-in and login-link paths from copying a browser zone onto employees
  (or warn HR when an employee's zone differs from their schedule zone).
- **Where.** `pb_hr_workforce/models/hr_attendance.py:39` (`_pb_local_tz`);
  `pb_hr_workforce/models/attendance_weekentry.py:67-77`;
  `pb_attendance_flow/wizards/attendance_import.py:61-65`. Sign-in path is in
  the standard `res.users._login` (tz cookie) and the hr login-to-employee sync.
- **Confidence.** High that the paths exist and that stage 3 widens the
  effect. Live size unknown (no server access).

### N2. Excel "Clock records" can drop raw taps when person zone ≠ pay rule zone — MEDIUM

- **What I did.** Read the export code after the zone change.
- **What happened.** `zones[emp]` is now the person's zone
  (`time_review.py:395`). Raw taps are only added when the cell zone equals
  it (`time_review.py:431-434`); the cell zone is the pay rule zone when the
  person has a rule with its own zone. Before stage 3 `zones[emp]` was the
  schedule zone, which normally equals the rule zone, so taps appeared. Now a
  Sydney-zoned person on a Jakarta rule gets no taps in that column.
- **What should happen.** Taps should show in the cell's zone whatever the
  person's own zone.
- **Where.** `pb_time_hub/models/time_review.py:395`, `:429-435`.
- **Confidence.** Medium — code reading only; my DEMO people had no pay rule
  with its own zone, so I did not see it happen.

### N3. Day view small grey text below 4.5:1 — LOW

- Department line, shift time line and zero-hour numbers in the new day view
  measure **4.41:1** on white (needs 4.5). New screen, so new fault.
- Where: `pb_time_hub/static/src/scss/day_sheet.scss` (muted text colour).
- Confidence: high (measured on the rendered page).

### N4. Day view column heading not translated — LOW

- In Vietnamese the first column heading reads "PERSON" / "DAY". It is a
  plain text literal in the template, so it cannot be translated.
- Where: `pb_time_hub/static/src/xml/day_sheet.xml:77`.
- Confidence: high (seen in Chrome in vi_VN).

### N5. Vietnamese: three different date styles on one screen — LOW

- Period header (browser): "Thứ 2 14 Tháng 12 – CN 20 Tháng 12 2026"; day view
  title (server): "Th 2 14 thg 12"; Exceptions: "Thứ 5 17 Tháng 12" and in
  capitals "THỨ NĂM 17 THÁNG 12". English is consistent ("Mon 14 Dec").
- Cause: the browser uses luxon `ccc d LLL`, the server uses babel
  `EEE d MMM`; these give different Vietnamese forms.
- Where: `pb_wf_kit/static/src/js/wf_time_picker.js` (`dayLabel`) vs
  `pb_time_hub/models/time_format.py` (`day_label`).
- AM/PM stays English in Vietnamese (owner decision, not a finding).
- Confidence: high (seen in Chrome).

### N6. Day view ignores the Timeline's focus choice — LOW

- With "Needs review" or "With entries" chosen on the Timeline, the day view
  still lists everyone, so it can show more people than the tile said.
- Where: `pb_time_hub/models/time_review_day.py:80-83` (always `'all'`).
- Confidence: high.

### N7. Excel "Period" not in the one format — LOW

- Definitions sheet reads "01 Oct 2026 to 31 Oct 2026" (before: ISO dates, so
  this is better, but not "Thu 1 Oct 2026").
- Where: `pb_time_hub/models/attendance_export.py:89`.

### N8. Phone width: clock columns off-screen in the day view — LOW

- At 390 px the drawer is full width and the page does not overflow, but the
  row table scrolls sideways (954 px in 291 px), so Clock in / Clock out are
  hidden until you scroll. Timesheets is desktop-first, so low.

### N9. Next-day shift end not marked in the day view row — LOW

- The shift text on a row shows e.g. "10:00 PM – 06:00 AM" without "next day"
  / "(+1)"; the expanded clock records do say "next day". Clear enough in
  practice; noted for consistency.
- Where: `pb_time_hub/static/src/xml/day_sheet.xml` (shift cell).

## Findings — older behaviour (not caused by stage 3)

- **Line managers cannot open the Timeline at all** ("The Time hub is
  restricted to attendance officers."). So "a line manager sees only their
  people" in the day view cannot happen; they see nothing. Older design.
- **Week picker month is English in Vietnamese** ("14 – 20 Dec"). Stage 3
  re-ordered the label (day before month) but kept the hard-coded English
  month names that were already there. Worth fixing with N5.
  `pb_wf_kit/static/src/js/wf_context_service.js:52-66`.
- Many Timeline words untranslated in vi_VN: weekday headers Mon..Sun,
  Week/Fortnight/Month, "Edit weekly entries", "Download Excel",
  "8 days to review", "2 to review", "Name, A to Z", "All employees",
  "With entries", "Department", "Job", "695 employees".
- Filter-kit zero-count options 2.42 / 1.82:1 and "More filters" divider 2.56:1
  on Hours grid and Exceptions (selectors untouched by stage 3).
- Portal schedule past days faded to 2.2–2.4:1. Portal clock hint "Tap to start
  your day" 4.44:1 (did not compare with base).
- Night hours stay 0 for a full night shift unless a night overtime request
  exists — older meaning of the measure.
- Onboarding "Welcome to Payobook" tour and coach pop-ups cover content and
  block clicks at 390 px.
- Portal fix form still has typed "Check-in (HH:MM, optional)" boxes; ack page,
  leave and overtime portal dates not moved — the builder listed these as left.
- "Fix on Exceptions" opens the person's week, not the single day — builder
  listed it.

## What passed

- **Day view vs Timeline**, all 91 days / 712 rows: tile totals = sheet totals
  for all six measures every day; tile people = clocked rows; every row's
  hours = the Timeline cell. Person view for a Sydney night worker and a UTC
  person on HCM schedule correct, with the zone line. Daylight-saving day
  correct. A mixed-zone day says "3 zones on this list".
- **Chrome 1440, HR officer**: tile "Open Mon 14 Dec: 6 people with clock
  records"; drawer "6 of 8 clocked in · 2 no clock times", zone line, chips,
  "/" search, row expand with "10:00 PM In By hand / 06:00 AM Out By hand ·
  next day", arrows to the next day, person view and Back, "Fix on Exceptions"
  lands on that person's week. 40 Tab presses stay inside the drawer with a
  visible outline; Esc closes it and focus returns to the tile.
- **Text sweep** (Timeline, day view, expanded row, person view, Hours grid,
  Exceptions, Import, Time clocks, portal Timesheet / Clock / Schedule): no
  24-hour times, ISO dates, US dates, seconds, "UTC", "Odoo", JSON or raw field
  names. 12:00 AM / 12:xx PM edges and midnight crossing read correctly.
- **Excel**: dates are real dates (`ddd d mmm yyyy`), punch cells real times
  (`hh:mm AM/PM`), so they sort.
- **Speed**: 411-person day 0.78–0.95 s on the server, 32–45 queries, 408 KB.
  (Most of the time is in building the sheet context; the week calculation for
  the same week is 0.28 s.) Click to rows ~1.2 s in Chrome on a loaded laptop.
- **Access by RPC** (copy of the walk database): officer OK; officer asking for
  an other-company person gets 0 rows and no name; forcing another company →
  access error; line manager, employee and portal user → refused; an officer of
  another company sees only their own company. The raw-punch method is refused
  for employee, portal and other company. No private field leaked.
- **Shared kits**: Time off, Overtime, Approvals inbox, People, Close & send
  (attendance control), Leave calendar and week grid, base vs new at 1440:
  no console errors (other than missing website logo images on my copies), no
  "Odoo". Pixel differences: control 0; others small and explained — tab count
  and "/" key colours (intended contrast change), week label "Dec 14 – 20" →
  "14 – 20 Dec" (intended), a 1 px line on the calendar (looks like the
  current-time line), and on Overtime the tour pop-up appeared on one
  screenshot only. Nothing shifted or broken. Esc now closes only the top
  drawer on every kit drawer (intended).
- **Stage 1 leftovers**: "Raised by" (with "The system" for automatic) and
  "+N more" checked by code and by passing tests (`test_at_most_three_names`,
  `test_inbox_says_who_raised_a_fix`); the inbox honours the "internal" flag.
  Claimed contrast fixes (late chip, key hint, tab counts) measured above
  4.5:1. Fixes waiting from before the release will not have a "Raised by"
  line.
- **Upgrade**: base copy upgraded from base code to new code (7 modules): no
  errors, no new warnings for these modules.
- **White-label**: no "Odoo" in any added user string, template, translation
  or on any screen I opened.

## Tests

Fresh copies of `or8_walk`, ten modules, base code vs new code.

| Module | Base | New |
|---|---|---|
| pb_attendance_flow | 73 | 73 |
| pb_attendance_policy | 64 | 64 |
| pb_clock | 115 | 115 |
| pb_close | 104 | 104 |
| pb_ess_workforce | 139 | 139 |
| pb_hr_workforce | 50 | 50 |
| pb_me_attendance_review | 33 | 33 |
| pb_time_hub | 36 | 50 (+14 day view tests) |
| pb_wf_kit | 17 | 17 |
| pb_filter_kit | 0 | 0 |
| **Total** | **631** | **645** |
| Failed + errors | 17 + 6 | 17 + 6 |

**Differing failure names: none.** The same 23 fail on both sides:
TestConnectorHttp ×5, TestT3bClockPages ×4, TestWeekEntry ×5 (test_06, 11, 13,
17, 18), TestDisableHttp ×2, TestP3aEmbeddability ×2,
TestTimeoff2P5Ess.test_my_leave_and_the_form_follow_a_correction,
TestWdgapQf3 ×2, TestWdgapQf3Http, TestWf2p6cAskAgainHttp.

The three changed older tests are honest, format only:
`pb_clock/tests/test_clock.py` '02 Nov 2026' → 'Mon 2 Nov';
`pb_clock/tests/test_d11.py` '07:30' → '07:30 AM';
`pb_ess_workforce/tests/test_p8_portal.py` '08:00'/'17:00' → '08:00 AM'/'05:00 PM'.

## What I did NOT check

- Any live database (no server access): the count of people whose own zone ≠
  schedule zone, which decides how big N1 is.
- N2 exercised with real data (no DEMO person had a pay rule with its own zone).
- "Raised by" and "+N more" on screen (the walk copy had no waiting fixes).
- Portal Clock page at 390 px (page timed out on my laptop).
- Approvals inbox in Vietnamese; portal pages in Vietnamese.
- Hover colours of primary buttons, and contrast of every chip state.
- Error state of the day view by forcing a server failure (code reading only:
  messages that mention technical words are hidden, a plain message shows).
- A company with no work schedule zone on real data (code path read: falls back
  to UTC).
