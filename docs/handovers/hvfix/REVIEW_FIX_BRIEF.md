# HVFIX review fix round (branch `hvfix-all`)

You are a builder. Work only in this worktree, on the files already changed by the
HVFIX A/B/C rounds (see `HVFIX_COMMON.md` and the three briefs and reports in this folder).
Do not commit, push, deploy or start services. Do not start other agents.

Standing rules (repeat of `HVFIX_COMMON.md`):
- White-label: the word "Odoo" must never appear in anything an end user can see or hear
  (labels, help, errors, translations). Technical identifiers stay as they are.
- User-facing words are very easy English; every new or changed string gets vi and id
  translations in the module's `.po` files (correct `#. odoo-python` / `#. odoo-javascript`
  tags, no duplicates, no fuzzy flags).
- Bump the manifest version of every module you change in this round.
- No absolute home-directory paths, passwords or customer data in any file.

An independent review of the combined diff found the items below. Fix all of section 1,
and all of section 2 unless one proves unsafe (then say why in the report).

## 1. Must fix

### 1.1 Dates with a time can show one day early
`pb_me_portal/models/pb_me_home.py`, `fmt_date` (about line 851) calls
`fields.Date.to_date(value)` first, which drops the UTC time. The old `date` widget and
`format_date` converted to the user's time zone first.
Affected real datetimes: Ask HR asked/closed dates, My Requests rows using `create_date`,
letters `issued_on` / `create_date`, privacy `published_on` / `answered_on`.
Scenario: a Vietnam employee asks HR at 06:30 on 8 Jan local time; the page says
"Asked 7 Jan 2027".
Fix: convert real `datetime` values with `fields.Datetime.context_timestamp` (user's
time zone) before taking the date. Plain `date` values must stay as they are. My Requests
(about line 1005) turns plain dates into midnight datetimes: keep those as dates so they
are not shifted. Extend `test_page_dates` with a 23:30 UTC value seen from
`Asia/Ho_Chi_Minh` (must show the next day) and a plain date (must not move).

### 1.2 Back-office Home lost "next holiday" for staff without an employee record
`pb_dashboard/models/home_data.py` (about line 1218) calls `pb.holidays.next_one()`.
`next_one()` used to fall back to the current company's calendar; after the privacy fix
it returns `False` unless exactly one active employee is linked in the current company.
Scenario: an HR administrator with no employee record, or switched to another company,
no longer sees the holiday under upcoming items.
Fix: the dashboard (internal users only) reads the current company's column, as
`_home_tet_months` already does (`Hol._column(env.company, ...)['next']`). Keep
`next_one()` strict for employees. Add a test: internal user with no employee still gets
the current company's next holiday; a portal employee still gets only their own.

### 1.3 Company contributions can be wrong on runs with back pay
`pb_payruns/models/pb_payruns.py`, `_company_contributions` (about line 2712) sums
`ABS(l.total)`. `pb_retro` overrides `_pb_slip_totals` to use the signed
`pb_backpay_band_amount` on back-pay lines; the new SQL bypasses that, so a correction
that lowers employer insurance is added instead of subtracted, and the board and full
run then disagree with the per-person panel, the native form and Home.
Fix: use the SQL only to detect "has a contribution line" and "mixed currencies". Take
the amount from the stored total (`run.pb_total_employer_cost`). Keep the "not worked
out" state for runs with no contribution line. Add or adjust a test so the board figure
equals the stored total.

## 2. Should fix

### 2.1 Employees whose company differs from the site's company
`_own_calendar` (pb_timeoff holidays) requires an employee in `env.company`; the other
`/my` pages (`_ess_employee`) fall back to the user's employee elsewhere. Result: Home
works but Holidays says "We could not find your work calendar". Fall back to the user's
only active employee, with that employee's company. Never widen to other companies'
calendars. Add a test.

### 2.2 Ask PayAI button
`pb_payai_desk/static/src/scss/desk.scss` (about line 215) has the same specificity as
the new `coach.scss` rule and loads later, so with the Desk on (its default) the top bar
may show a 52 px icon with no label. Make the intended look win in both cases (Desk on
and off), including the full-screen fallback row. Say in the report exactly what the
orchestrator should look at in Chrome.

### 2.3 Indonesian and Vietnamese gaps on the full pay run screen
In XML this diff touched, "Total cost", "What the company pays on top" and
"Take-home shown:" have no translation. Add vi and id for every string in the files this
diff touched in `pb_payruns` and `pb_pay` (XML, Python and JS), not only the three named.
List in the report how many strings remain untranslated in the rest of those two
modules (do not translate the rest in this round).

### 2.4 Weekly Close empty state with a department selected
With a department selected, a clean week says "No flags match this selection" and the
Clear button does not appear, because `isFiltered` ignores department and search.
Make `isFiltered` include department and search so Clear appears, and say
"No flags in this department" when only the department is selected. vi and id too.

## Checks
- Run every JS test file you touch, and the offline Python checks you can run.
- `python3 -m compileall` on changed modules; parse changed XML; `msgfmt -c` on changed `.po`.
- `grep -ri odoo` over added user-facing strings and translations: none.

## Report
Write `docs/handovers/hvfix/REVIEW_FIX_REPORT.md`: per item what changed (file and
function), tests added and their result, what could not be run offline and must be run
on a database, and what the orchestrator must check in Chrome. Unresolved questions go
in `REVIEW_FIX_NEEDS.md`.
