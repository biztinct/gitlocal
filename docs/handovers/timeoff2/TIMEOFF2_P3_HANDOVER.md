# TIMEOFF2 P3 — the "Leave calendar" tab (Month, By person, By department) and one calendar for two doors

Read first: `TIMEOFF2_LEDGER.md` (all rules, rulings, gotchas), `TIMEOFF2_P1_REPORT.md` and
`TIMEOFF2_P2_REPORT.md` (real names of what exists; they win over names written here), then
`TIMEOFF2_FACTS.md` sections E, G, K (F34, F35, F38, F50, F51), then the mock-up
`docs/design/time-off-poc.html` (function `calendar` with its three modes, CSS `.wall`, `.mg`, `.mc`, `.ml`,
`.mh` — the specification of layout and wording).
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2`. No push, no release, no server.

## 0. Scope and binding non-goals

In scope: (A) server reads; (B) the tab with three views; (C) Calendar › Leave calendar opens the same Month
view; (D) words, lessons, tests.
NOT in this phase: any change to holiday data, holiday writers or how days are counted (P4), the Holiday
calendar tab (P4), Leave records, Reports. The views READ holidays from each person's own working-hours
calendar exactly as stock counting does (F20) — so what the calendar shows as a holiday is what leave
counting skips. No manifest dependency between pb_timeoff and pb_hiring in either direction (ruling A9).

Hero moment: "By person" — one glance shows who is away, who is still waiting for a yes, each person's own
country's holidays, and the days when too many are out; pressing an empty day starts a request for that
person on that day.

## 1. Part A — server (`pb.timeoff`, officer gate unless stated)

- `get_calendar_month(scope, month)` → days of the month with, per day, `leaves:[{id, employee_id, name,
  kind, color, state ('approved'|'waiting'), from, to}]` and `holidays:[{name, kind_label, country_code}]`
  (distinct by name+date across the calendars of the people in scope). Cap 1000 leave rows + `truncated`.
- `get_calendar_people(scope, month, offset=0, limit=50)` → `{days:[{date, weekday, weekend}], rows:[{employee,
  cells:{date: {leave:{…}} | {holiday:{name, kind_label}} | {off:true} | {}}}], counts:{date: n},
  limit_per_day, total, kinds_used:[{name,color}]}`. `off` = no working time that day on the person's
  calendar (do not hard-code Saturday/Sunday); holidays = global rows on THAT person's calendar
  (`resource_id` empty, `time_type='leave'`, `calendar_id in [False, cal]`, company match). `counts` is over
  the whole filtered set, not the page. `limit_per_day` = max(3, 25% of the filtered people) → the "too many
  out" mark. One leave scan per month, capped like the heatmap (3000, "partial" note); one holiday read per
  distinct calendar; no per-person queries (R14).
- By department = the existing `_heatmap` narrowed by scope (P1's `get_overview` already does this — reuse).
- `get_calendar_month_public(month)` for the Calendar door: runs as the REAL user (no sudo, no officer gate),
  approved leave only, the kind's name only for officers / the person / their leave manager, otherwise
  "Time off" (copy the rule at `pb_hiring/models/shared_calendar.py:161-163`), companies = `env.companies`,
  cap 1000. Internal users only.
- States `confirm` + `validate1` = "waiting"; `validate` = "approved". Refused / cancelled never shown.

## 2. Part B — the tab

- Tab "Leave calendar" (third tab; deep-link verb `tab_calendar`; `setPlaceSub`). The shared line applies.
  Header: view switch "Month · By person · By department", "Today", ‹ month ›. The header's existing month
  switcher is the same state — one month for the whole page; do not show two.
- **Month** (mock-up `.mg`): Monday-first grid; each day lists up to 3 names as bars in the kind's colour
  (striped = waiting), "+N more" opens a small list for that day; holiday labels on top (with the country
  code when "All" countries); today marked; pressing a name opens the P1 person panel. Empty month: the grid
  stays, with one line "No leave matches these dates and filters."
- **By person** (mock-up `.wall`): sticky name column; day columns with weekday letter and number; a
  "People off" count row on top, amber when at or above the limit (tooltip says why); cells: solid kind
  colour = approved, striped = waiting, "H" on the soft indigo fill = holiday in that person's calendar,
  grey = not a working day, empty working day = press to open "Apply for" with that person and that day
  prefilled (uses P2's drawer). Arrow keys move between cells; Enter acts; every coloured cell has a text
  alternative (`title` + `aria-label`: name · kind · dates · approved/waiting). Paged 50 with Prev/Next.
  Key row lists only the kinds in view + "Striped = waiting for approval" + "H = holiday in that person's
  country".
- **By department**: the heatmap moved here from Overview unchanged in behaviour (click a cell → the
  existing day list). Remove it from Overview. The Learn anchors on Overview are untouched (R8); if any
  lesson step points at the heatmap, follow R6.
- States: loading skeleton; nobody matches; scan capped note; load failure with "Try again"; phone width —
  the grid scrolls inside its own container.

## 3. Part C — Calendar › Leave calendar opens the same Month view (FACTS F35)

- Build Month as an exported component `LeaveMonth` in pb_timeoff (`@pb_timeoff/js/leave_month`) with a
  `mode` prop: `officer` (inside TIME OFF: scope line, approved + waiting, press → person panel) and `public`
  (inside Calendar: no scope line, approved only via `get_calendar_month_public`, press → the existing
  read-only leave dialog through `pb.shared.calendar.open_record('leave:<id>')` if that model is in the
  registry, else no action).
- Register it in a registry category (e.g. `registry.category("pb_leave_month_view").add("default", …)`).
  In pb_hiring's `CalendarHub` the `leave` lens renders the registered component when present and falls back
  to today's `SharedCalendar leaveOnly` when pb_timeoff is not installed — the MISSION_LENSES precedent
  (`pb_mission/static/src/js/pb_mission.js:200-227`): a string-literal category name on both sides + a test in
  each module asserting the two spellings agree. Keep pb_hiring's lens label "Leave calendar", its subtitle
  and its search box behaviour (search filters names client-side in the Month view).
- This touches pb_hiring, another session's recent work: smallest possible diff, bump its version, run its
  calendar tests.

## 3b. Carried from P2 (small, do these first; rulings A15–A17)

- A15: approve-several runs in batches of 10 with visible progress and a stop between batches; per-person
  result list at the end. Test: 25 selected → three calls, progress shown, stop after the first batch leaves
  15 untouched.
- A16: the employee leave page's panel sentences follow the page's language (`/vi/`, `/id/`), not the
  account's. Test both.
- A17: single Approve/Refuse on a request waiting for someone else → "This request is waiting for <name>,
  not for you." (name only if readable by the officer; else "someone else"). Test.
- Browser items P2 could not see on screen — create the fixtures and check them now: "Ask again" from a
  sent-back request; a kind that needs a document (attach, file, see it on the request); a mixed
  approve-several result.

## 4. Part D — words, lessons, checks

vi_VN + id_ID (R5) — including the leave labels inside pb_hiring's leave lens if you touch them (F34 says
they are untranslated literals). Learn (R6): add `data-coach="wf-leave-calendar"` on the tab, registered as
reserved. Versions bumped; assets listed (R15).

## 5. Tests (numbered; report each by name)

Baseline first on a fresh copy (G2).
- T1 month read: approved + waiting shown, refused not; a leave across a month end appears in both months;
  scope narrows; cap sets `truncated`.
- T2 people read: holiday on person A's calendar is "H" for A and a working day for B on another calendar;
  non-working day from the calendar (a person with a Mon–Sat calendar shows Saturday as working);
  `counts` over all pages; `limit_per_day` rule; paging; query count independent of page size.
- T3 public read: a plain employee sees approved only, kind name hidden for colleagues, own kind shown; a
  leave manager sees their team's kinds; other company invisible; portal user refused.
- T4 heatmap by scope equals the old heatmap when scope is empty.
- T5 registry seam: category literal identical in both modules; with pb_timeoff's component absent the
  Calendar lens still renders (static test on the fallback branch).
- T6 foreign pins and suites as P1 T10 + `pb_hiring` calendar tests.
- T7 translations (P1 T11 recipe). T8 performance on the seeded 4,500-people copy: By person first page and
  Month under 1.5 s warm.
- T9 browser, officer: three views; month change and Today; scope change; press a name → person panel; press
  an empty day → Apply prefilled with person and date, file it, the cell turns striped without a reload;
  "+N more"; keyboard only; phone width; console clean.
- T10 browser, plain employee: Calendar › Leave calendar shows the same Month view with approved leave only
  and no kinds for colleagues.

## 6. Self-review and report

As P1 §8: `TIMEOFF2_P3_REPORT.md`, feature-scoped commits, summary under 400 words, PAUSE protocol.
