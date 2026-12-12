# TIMEOFF2 P7 — guided fix for a holiday blocked by a leave request, and "By person" first

Owner rulings 2026-12-10 07:50 Sydney (O13, O14 — add them to the ledger):
- **O13** YES: HR gets a guided way to fix a leave request that blocks a holiday from being added.
- **O14** On TIME OFF › Leave calendar, "By person" is the default view and comes BEFORE "Month" in the switch.

Read first: `TIMEOFF2_LEDGER.md` (all rules R1–R15, gotchas — G3, G28 above all), `TIMEOFF2_P4_REPORT.md`
(the catch-up review, "Cannot be added yet"), `TIMEOFF2_P5_REPORT.md` (Change a balance: add days /
correction entry, what is refused on which kinds). Real names in the reports and the code win over names here.
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2` (branch `timeoff2`, currently equal
to `origin/19.1`). No push, no release, no server. Standing rules: the word "Odoo" never in a user-visible
string; no customer names in strings, fixtures or tests; vi_VN + id_ID for every new string (R5); plain,
short screen wording; no credentials or customer data in commits.

## 0. Scope and binding non-goals

In scope: (A) view order and default; (B) the guided fix; (C) words, tests, versions.
NOT in scope: any change to how stock counts or validates leave; any automatic change to a leave request or
a balance (every change is a button an officer presses after seeing what it does); the upgrade must write
no holiday row, no `hr.leave`, no allocation (same silent-upgrade proof as P4 T1 / P5).

## 1. Part A — "By person" first (small)

`pb_timeoff/static/src/js/timeoff_calendar.js`: `views` getter order → By person · Month · By department;
`recallView()` falls back to `"person"` (both fallbacks, :36 and :38) — a remembered choice still wins.
The Calendar › Leave calendar door in pb_hiring (public Month view) is unchanged. Update any test, Learn
step, lesson text or practice replica that states the order or assumes Month opens first (R6); deep-link
verb `tab_calendar` keeps working. Browser check: fresh profile opens By person; the remembered view wins.

## 2. Part B — the guided fix (O13)

Today (`pb_timeoff/models/holiday_catchup.py` `_would_refuse`, :103-164, :321, :391-422;
`pb_timeoff/static/src/js/timeoff_holidays.js:276`): a missing holiday whose dates are covered by a leave
request that stock's balance check would refuse on re-count is shown as "Cannot be added yet" with a
sentence naming the person, is not ticked and is never tried. HR has no next step on the screen.

Build:
- Server, read-only: `pb.holidays.catchup_blockers(country_code, calendar_id, key)` (same gate as the
  preview) → for that holiday, each blocking request: `{leave_id, employee, kind, dates, days, state_label,
  left_now, short_by, can_add_days, add_days_refusal, can_refuse, waiting_for}`. `short_by` is the exact
  number of days that, once added to that person's balance for that kind, makes stock accept the re-count —
  compute it with the same check `_would_refuse` runs (savepoint, rolled back), not by arithmetic alone;
  prove it in a test (add `short_by` → no longer blocked; add `short_by − 0.5` → still blocked).
  Find out FIRST and state in the report the exact stock condition that refuses (which states, which kinds,
  negative-allowed kinds, accrual plans) — do not re-derive more than P4's report already gives.
- Screen: on a "Cannot be added yet" row, a button "Fix this" opens a small panel (same drawer style as the
  review): title "Why <holiday> cannot be added yet", one card per blocking request in plain words —
  "<Name> has a request for <N> days of <kind> (<dates>), but only <M> days left. Adding this holiday
  re-counts that request, and the system refuses a request that is over its balance." Then the choices,
  each a button that says what it does:
  1. **"Add <short_by> days to <Name>'s balance"** → P5's Add days path (real user, stock approve), reason
     prefilled "To allow the holiday <holiday> on <date>" and editable, required. Hidden with the plain
     refusal sentence when P5 would refuse (own allocation, policy-frozen kind, accrual plan…).
  2. **"Open the request"** → the existing request view / queue card for that leave, where the officer can
     refuse it with a reason through the existing `act` path (no new approval logic; if the request is
     waiting for someone else, show P3's "waiting for <name>, not for you").
  3. **"Leave it for now"** → closes; the holiday stays un-added.
  After 1 or 2 the panel re-reads; when nothing blocks any more it says "<holiday> can be added now" and the
  review row becomes tickable without reopening the review. Nothing is added automatically.
- The same refusal can hit the ordinary writers ("Add a day", import publish). Where today they surface
  stock's raw error, catch that one case and show the same plain sentence with "Fix this" opening the same
  panel (if a writer cannot identify the blocking requests cheaply, show the sentence and a pointer to the
  Holiday calendar review — say which in the report).
- Access: the panel and its reads need the catch-up gate (Time Off administrators); "Add days" needs what
  P5 requires. Other company's people never listed.
- States: loading, read failure with "Try again", request already fixed by someone else (re-read shows it
  gone), phone width.

## 3. Part C — words, lessons, checks

vi_VN + id_ID; Learn anchor only if a new reserved anchor is needed (R6) — otherwise none. Bump
`pb_timeoff` (and `pb_learn` / any module touched); assets listed (R15).

## 4. Tests (numbered; report each by name)

Baseline first on a fresh copy (G2); known baseline failures compared BY NAME.
- T1 view order + default fallback (static/JS-level test as the module does it today).
- T2 `catchup_blockers`: one blocking request; two on the same holiday; `short_by` exactness (above);
  half-day and hour kinds; a kind where Add days is refused → `can_add_days` False with the sentence;
  other-company person not listed; non-administrator refused.
- T3 after Add days through the panel path the preview no longer marks the holiday blocked and
  `catchup_apply` adds it; the leave's days before → after reported; balances equal stock's.
- T4 after refusing the request the holiday is no longer blocked.
- T5 ordinary writer path shows the plain sentence, not a raw error.
- T6 silent upgrade from the live versions (pb_timeoff 19.0.1.22.0) on a kept copy: no `hr.leave`,
  holiday, allocation or mail message written.
- T7 foreign suites: pb_timeoff, pb_hiring calendar tests, pb_workforce_setup holidays, pb_leave_setup,
  pb_ess_workforce, Learn truth tests if pb_learn touched; translations parse (R5 recipe).
- T8 browser (local copy, fixture): By person opens first; a blocked holiday → Fix this → add days →
  "can be added now" → tick → add → "H" appears on By person for that country; the refuse path; a kind
  where adding days is refused; Vietnamese; phone width; console clean.

## 5. Self-review and report

`TIMEOFF2_P7_REPORT.md` (what was built with file:line, each test by name with result, deviations, the exact
stock refusal condition found, module list + versions + suggested `tools/release.sh` tier), feature-scoped
commits ending with the Opus co-author line, ledger updated (O13, O14, new gotchas), summary to the caller
under 300 words. PAUSE protocol as P1 §8.
