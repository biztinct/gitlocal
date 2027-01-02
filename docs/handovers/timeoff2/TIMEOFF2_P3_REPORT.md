# TIMEOFF2 P3 — report (Leave calendar tab, one Month view for two doors, items carried from P2)

Built from `TIMEOFF2_P3_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O7, A1–A18) and `TIMEOFF2_FACTS.md`.
Worktree `timeoff2`, local only (R11, R12): nothing pushed, nothing released, no server touched. No holiday data,
no holiday writer and no day counting changed.
Hero moment, as built: Leave calendar › By person — one row per person, one cell per day; solid = approved,
striped = waiting, "H" = a holiday on that person's own working calendar, grey = not a working day there, a
"People off" row on top (amber at the limit). Pressing an empty day opens "Apply for" with that person and that day
filled in; filing it turns the cell striped at once (no page reload).

## What was built (files)

| Part | Files |
|---|---|
| 3b A15 approve several in batches | `pb_timeoff/static/src/js/pb_timeoff.js` (`BULK_BATCH = 10`, `bulkApprove` loops in batches, `stopBulk`, progress line + bar, what was not sent stays ticked), `pb_timeoff/static/src/xml/pb_timeoff.xml` (progress row with "Stop", "Stopped." line in the result box), `timeoff_apply.scss` |
| 3b A16 page language on My Leave | `pb_ess_workforce/static/src/interactions/leave_form.js` (sends `<html lang>`), `pb_ess_workforce/controllers/portal.py` (`_ess_in(page_lang)`: an installed language only, else the account's) |
| 3b A17 routed single press | `pb_timeoff/models/timeoff_request.py` (`_pb_routed`, `_pb_waiting_for`: the open seats of the active step, read AS THE REAL USER; unreadable → "someone else"), `pb_timeoff.py` `act` (AccessError on a routed request → that sentence), `act_many` uses the same sentence |
| A server reads | new `pb_timeoff/models/timeoff_calendar.py`: `get_calendar_month(scope, month)`, `get_calendar_day(scope, day)` (new — "+N more"), `get_calendar_people(scope, month, offset, limit, only_off)`, `get_calendar_heatmap(scope, month)`, `get_calendar_month_public(month)`; helpers `_cal_leaves` (one SQL read built from the ORM's own domain query), `_cal_emp_calendars`, `_cal_working`, `_cal_holidays`, `_cal_shown_days`, `_cal_country_of_places`. `timeoff_tabs.py` `get_overview(..., with_heatmap=True)` (optional keyword; default answer unchanged) |
| B the tab | new `pb_timeoff/static/src/js/timeoff_calendar.js` (`PbtoCalendar`, `PbtoWall`), `xml/timeoff_calendar.xml`, `scss/timeoff_calendar.scss`; `pb_timeoff.js`/`.xml`: third tab "Leave calendar" (`data-coach="wf-leave-calendar"`, deep-link verb `tab_calendar`, `setPlaceSub`), ONE month for the page (`state.month`, `shiftMonth`), the hero's month switch and the Overview heatmap removed, `applyFor(emp, day)` |
| C one Month view, two doors | new `pb_timeoff/static/src/js/leave_month.js` (`LeaveMonth`, `mode` "officer" / "public", registered as `registry.category("pb_leave_month_view").add("default", …)`), `xml/leave_month.xml`, `scss/leave_month.scss` (self-contained tokens: it is drawn inside the Calendar area too). `pb_hiring/static/src/js/shared_calendar.js` (+14 lines: `leaveLens()` looks the view up, falls back to `SharedCalendar leaveOnly`), `pb_hiring` version only |
| D words, Learn, versions | `pb_timeoff/i18n/vi_VN.po` (+44 entries, 12 existing given the place/flag they now need), `id_ID.po` (+48, 8), all appended as text; `pb_learn/static/src/anchors.json` (`wf-leave-calendar`, reserved); versions below |
| Tests | `pb_timeoff/tests/test_timeoff2_p3.py` (20), `pb_ess_workforce/tests/test_timeoff2_p3_ess.py` (1, HTTP), `pb_hiring/tests/test_leave_month_seam.py` (2); one assertion in `test_timeoff2_p2.py` follows A17 (`'not for you'`) |

Versions: `pb_timeoff` 19.0.1.18.0 → **19.0.1.19.0**, `pb_ess_workforce` 19.0.1.6.0 → **19.0.1.7.0**, `pb_hiring`
19.0.2.31.8 → **19.0.2.31.9**, `pb_learn` 19.0.20.13.38 → **19.0.20.13.39**. Six new assets, all listed in the manifest.

## Deviations from the handover (with reasons)

1. **A coloured cell is a day that counts.** The mock-up paints every day between first and last. Here a request
   is drawn only on the person's working days with no holiday on their calendar (stock's own counting rule, F20);
   a weekend or a holiday inside a request shows as grey / "H". So the calendar never shows a day off that the
   balance does not take, and "People off" counts only those days. Same rule in Month, By person and the counts.
2. **Month (inside TIME OFF) sends each day's first 3 names and the day's total; "+N more" asks the server for that
   one day** (`get_calendar_day`, new). The handover's "cap 1000 + truncated" left the 4,520-person country's
   December (2,279 requests) with empty-looking late days. TIME OFF's Month now reads up to 3,000 (the heatmap's
   cap, "partial" note above it) and the payload stays small. The Calendar door keeps the handover's shape (every
   request, cap 1000, its own "Showing the first 1000…" note) because its name search filters on the screen.
3. **Payload shape:** per day `leave_ids` (+ `count`), the requests once in `leaves` — not a full request object
   repeated on every day (size).
4. **Order of names on a day:** by first day, then name — a request spanning days keeps its place, like a bar.
5. **By person has two quick choices, "Everyone N" / "Off this month N"** (not in the mock-up). With 4,520 people,
   page 1 by name is mostly empty rows; "Off this month" lists only the people with a day of leave (1,808).
6. **"H = holiday where that person works"** instead of "…in that person's country": holidays are read from each
   person's own working calendar (the handover's rule); "country" would over-promise until P4. "H" is translated
   ("L" in Vietnamese and Indonesian), so the key and the cells agree.
7. **The hero's month switch is gone**; the Leave calendar head carries the page's one month (Overview's numbers do
   not depend on a month once the heatmap moved). `get_overview` is still called with the month (unchanged API).
8. **A17 also changes the bulk sentence** to the same "This request is waiting for <name>, not for you." (P2's
   "This step is waiting for someone else. Open the request…" is gone). P2's test asserted the old words; it now
   asserts `'not for you'`.
9. **A16 by a parameter:** the page sends `document.documentElement.lang` ("vi-VN"); only an installed language is
   taken ("vi" alone maps to the installed "vi_VN"), anything else keeps the account's language.
10. **Speed:** the first build (ORM reads) took 1.5 s (By person) / 1.6 s (Month) for 4,520 people — over the target.
    The requests are now read with ONE SQL select built from the ORM's own `_search` query (record rules still apply
    to the Calendar door's real-user read), names with one select, kinds through the ORM. Numbers below.
11. **Calendar door, public mode:** holidays shown are the reader's own calendar's (their employee record); no
    country code there (one person, one calendar).

## Tests (local, `~/odoo19`, fresh copies of `sf_t2_base`; F10 command + `pb_wf_kit`, `pb_updates:TestUpdatesP4`, `pb_schedule:TestP2Sidebar`, `biz_approval_workflow:TestPeople`, `pb_approval_config:{TestInboxScopes,TestInboxBulkBank,TestWdgapQf1Bulk}`, `pb_hiring:TestSharedCalendar`, `pb_hiring:TestLeaveMonthSeam`)

| Run | Code | Result |
|---|---|---|
| before | P2 as committed (`bb1e8f5d2`, exported archive) | 1,002 tests: 27 failed, 13 errors (the 40 names P1/P2 list) |
| final | P3 as committed | 1,025 tests: 27 failed, 13 errors — exactly the same 40 names; the 23 new tests all pass |

The 40 names are P1's list (TIMEOFF2_P1_REPORT.md) unchanged: the old pb_timeoff / pb_leave_setup names, the December
holiday test, and other modules' Learn / PayAI / portal / clock tests.

| # | Result |
|---|---|
| A15 | Pass — `test_a15_approve_several_in_batches_and_stop` (25 requests: first call of 10 → 10 approved, 15 untouched; two more calls finish; the JS batches by 10 and checks Stop between batches). Browser: 30 ticked → "10 of 30 approved…" → Stop → "Stopping after this batch…" → "20 approved / Stopped. 10 requests were not touched and are still ticked." → "Approve 10 selected" carried on |
| A16 | Pass — `TestTimeoff2P3EssLang.test_a16_the_panel_follows_the_page_language` (HTTP: en / none / unknown → English; vi-VN, id-ID, "vi" → that language's own sentences; the account language untouched) |
| A17 | Pass — `test_a17_one_press_on_someone_elses_step_says_who` (approve and refuse → "This request is waiting for TF2P3 Other Boss, not for you.", request untouched, bulk says the same), `test_a17_a_name_the_officer_may_not_read_is_someone_else` |
| T1 | Pass — approved + waiting, refused not, other company not; not drawn on own holiday / weekend; Mon–Sat person drawn on Saturday; across the month end in both months; scope by department and search; scan cap → `truncated` (officer 3,000, door 1,000); busy day → 3 names + `count`, `get_calendar_day` returns all 5 in the same order, narrowed by the line |
| T2 | Pass — holiday on A's calendar = "H" for A, a request day for B on the Mon–Sat calendar; Saturday off for A, working for B, Sunday off for B; `counts` identical with page size 1 and 50; `limit_per_day = max(3, ceil(25 %))`; paging by name; "only off"; query count for 13 rows ≤ 2 rows + 3 |
| T3 | Pass — plain employee: own approved leave with its kind, waiting / refused / other company never; any colleague row says "Time off"; leave manager sees the team's kinds (approved only); officer all kinds, approved only; portal refused |
| T4 | Pass — `get_calendar_heatmap(None)` == `_heatmap` == `get_overview()['heatmap']`; narrowed by department; `with_heatmap=False` → empty, numbers unchanged |
| T5 | Pass — literal `pb_leave_month_view` identical in both modules (a test in EACH module), fallback branch present, no manifest dependency either way |
| T6 | Pass — `pb_mission`, `pb_wf_kit`, `pb_schedule:TestP2Sidebar`, `pb_learn` (anchor registry incl. the new reserved anchor), `pb_updates:TestUpdatesP4`, `pb_ess_workforce`, `pb_leave_setup`, `biz_approval_workflow:TestPeople`, `pb_approval_config` inbox / bulk, `pb_hiring:TestSharedCalendar` + `TestLeaveMonthSeam`: same names failing before and after |
| T7 | Pass — `test_t7_new_words_in_both_languages`, `test_t7_no_tenant_name_and_no_odoo_in_new_files`; every template term (Odoo's own extractor) and every `_t()` of the new files has a non-empty vi + id entry with the JavaScript flag; `msgfmt --check-format`: the same 2 pre-existing duplicate errors per file (G12), nothing new; no msgstr says "Odoo" |
| T8 | Pass — numbers below |
| T9 | Pass with limits — below |
| T10 | Pass with one limit — below |

### T8 performance (seeded copy `tf2_p3_seed`: 4,520 active people in Vietnam, 307 Indonesia, 301 Singapore; December 2026 holds 2,279 live requests for Vietnam; walk login = Administrator; ORM cache cleared before each call; best warm of 2)

| Call | Indonesia (307) | Vietnam (4,520) | All (5,128) |
|---|---|---|---|
| By person, page 1 of 50 | 0.10 s | **0.27 s** | 0.33 s |
| By person, "Off this month" | 0.10 s | 0.22 s | 0.30 s |
| Month | 0.07 s | **0.27 s** | 0.35 s |
| By department (the old heatmap read, now with field-only reads) | 0.05 s | 0.45 s (old code path: 1.9 s) | 0.50 s |
| Calendar door (Administrator, 1,000 cap) | — | — | 0.14 s |

Before the SQL read, the same calls took 1.50 s / 1.63 s (Vietnam) and 2.2–2.5 s (All). Query count of By person does
not grow with the page size (T2).

### T9 browser (officer) — local server on a private port, `tf2_p3_seed`, headless Chrome via Playwright (G18)

Walk fixtures made ON THE COPY only: walk passwords, a plain internal login linked to a Vietnam employee, one holiday
"DEMO Year-end holiday" (Fri 18 Dec) on the Vietnam working calendar (a holiday write re-counts leave on that copy —
G3, accepted for a throwaway copy), "DEMO Sick leave (VN)" set to need a document, one request marked sent back.
Desktop 1440 × 900 inside the Workforce shell:
- Tabs "Overview · Balances · Leave calendar", the anchor present, no month switch in the hero.
- Month (Vietnam): holiday label on the 18th and no names under it; striped waiting bars; "+N more" (22 days) →
  "Tuesday 1 December · 153 people off" with every name (scrolls inside, 300 px), focus moves into it, Escape closes
  it and focus returns to "+N more"; a name → the person panel; Escape → focus back on the name.
- Next month → January 2027; Today (disabled on the current month) → December 2026.
- By person: weekday letters + numbers, today outlined, "People off" counts (weekends and the holiday empty), "H" only
  for people on the Vietnam calendar, grey weekends; cell labels e.g. "DEMO P1 Agus Goh 0986 · DEMO Annual leave (VN)
  · 3 Dec to 4 Dec · approved", "Abdul Rohman · Fri 18 Dec · DEMO Year-end holiday · Public / festival holiday".
  Keyboard: Arrow keys move cell to cell, End → last day, Home → the name, Enter on the name opens the panel.
  Pressed an empty future day (Fri 11 Dec) → "Apply for DEMO P1 Agus Goh 0786", 11–11 Dec, "DEMO Annual leave (VN)",
  "1 day of DEMO Annual leave (VN) for …" → File leave → that cell became striped "· waiting for approval" with no
  reload. "Off this month" → 11 for the search; a search with no match → "Nobody matches" + "Clear the filters".
- By department: the heatmap (5 departments), title "Absence heatmap"; Overview no longer shows it, queue intact.
- 390 px: html 390/390 and the page 330/330 wide (never scrolls sideways); the month grid (700) and the wall (1,022)
  scroll inside their own boxes; the head wraps, the view switch takes its own line.
- Vietnamese (account language vi_VN): "Lịch nghỉ phép", "Tháng · Theo người · Theo phòng ban · Hôm nay", "Tháng 12
  2026", the Month key.
- Carried from P2: "Ask again" on the sent-back card → drawer "Ask again", filled from the request, "Send for approval"
  enabled and sent; a kind needing a document → "A document is needed for this kind of leave.", a PDF listed (1 KB),
  filed, the request carries the attachment; approve several in batches + Stop (A15 row above) and a mixed result
  "9 approved, 1 needs you to open it · DEMO Seed VN 3595: This request is no longer waiting for approval." (one ticked
  request approved through the server meanwhile).
- Console: no errors on any of these screens.
- Contrast (measured): holiday text 7.0, "too many" amber 4.5, muted 4.76 (weekend day letters raised from 3.06 to the
  muted colour), "+N more" 6.5, name bars ≥ 13.7, today number 5.05.

Not seen on screen: the A17 sentence as a toast (checked through the same server call the Approve button makes —
"This request is waiting for DEMO approver, not for you."); By person in Vietnamese (an onboarding overlay blocked the
headless click; its words are checked in the catalogues and by the extractor); the amber "too many out" cell (the
limit is 1,130 people for 4,520 — never reached on the copy; covered by T2 and the template).

### T10 browser (plain employee, Calendar › Leave calendar)

The lens renders the same Month view in its own head ("Leave calendar · Approved employee leave", name search, Today,
month). December: no request (none visible to this person) and "No approved leave matches these dates and filters.";
January 2027: their own approved leave named with its kind, no striping (approved only). HR through the same door:
every kind named, approved only, the "Showing the first 1000 requests…" note (1,490 approved across three
countries), the name search narrows to one, a name opens the existing read-only request dialog (the Calendar area's
`open_record`, unchanged — it shows that dialog's own Save/Discard buttons as before). A colleague's leave shown as
"Time off" could not be seen on screen: stock rules let a plain employee read only their own requests (T3 covers it).

## Release notes (for the combined release at the end of the programme)

- `pb_timeoff` **19.0.1.19.0**, `pb_ess_workforce` **19.0.1.7.0**, `pb_hiring` **19.0.2.31.9**, `pb_learn`
  **19.0.20.13.39**. No new field, no data change, no migration.
- New assets (`leave_month.js/.xml/.scss`, `timeoff_calendar.js/.xml/.scss`) and new `.po` entries: purge
  `/web/assets/%` and restart (code translations need the restart, F48).
- pb_hiring and pb_timeoff must ship together for the Calendar door to show the new Month view; either one alone
  works (fallback = the old leave-only calendar).

## Open questions for the architect

1. The "too many out" limit is a quarter of the people shown (never fewer than 3): for 4,520 people that is 1,130 and
   never lights up. Per department, or a fixed share per team, would be more useful — keep as ruled?
2. On the seeded copy 16 of the 4,520 Vietnam people sit on another calendar (the company's UTC calendar) and get no
   "H" for the Vietnam holiday — true to how their days are counted today (P4's subject).
3. The Calendar door's request dialog (pb_hiring `open_record`) shows Save/Discard on a read-only request — not this
   phase's code; worth a small fix in the Calendar area?
4. Kind colours: the demo data gives several kinds the same colour (all three "Annual leave" kinds teal), so the key
   and bars cannot tell them apart in "All". A colour per kind is a setup matter, not code.
