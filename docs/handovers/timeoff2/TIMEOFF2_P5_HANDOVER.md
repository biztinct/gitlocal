# TIMEOFF2 P5 — "Leave records", balance changes with a reason, "Reports", and the close-out

Read first: `TIMEOFF2_LEDGER.md` (all rules; rulings O3, O6, A3, A4, A7, A10, A13; gotchas G4, G5), the
P1–P4 reports (real names win), then `TIMEOFF2_FACTS.md` F12–F19, F39–F44, F50–F51 and gaps L1–L4, L13–L15,
then the mock-up `docs/design/time-off-poc.html` (functions `records`, `adjustOpen`, `reports`, `atRisk`).
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2`. No push, no release, no server.

## 0. Scope and binding non-goals

In scope: (A) Leave records tab; (B) "Change a balance" — add days, take days away; (C) Reports tab;
(D) the fourth quiet number on Overview and the "no Country of Work" line; (E) Indonesian sweep of this
page's older strings; (F) lessons, tests, close-out notes.
NOT in scope: any change to how leave is requested, approved or counted; payroll; new chart libraries (A7);
a general-purpose ledger table (A4 — the only new table allowed is the small correction table of Part B).

Hero moment: Reports — one screen that answers "how much leave has been taken, how much is left, who is
about to lose days, who has not had a break" without a spreadsheet.

## 1. Part A — "Leave records" tab (fifth tab; verb `tab_records`)

- Country required (P1 chooser when "All"). Header: kind select (the country's kinds), view switch
  "Year summary · Every entry", year ‹ › (default the current leave year), "Change a balance", "Download".
- Year summary: one line per person (paged 40, totals row over the whole filtered set): Carried in · Given ·
  Changed by HR · Expired · Taken · Booked · Waiting · Left. Numbers from P1's `_pb_ledger_numbers` plus the
  classification P1's person panel already does (F18); "—" where carried-in is not marked (L2). Row press
  opens the person panel on that kind. Left must equal the Balances cell (test).
- Every entry: newest first, paged 80: Date · Employee · What happened · Days (brackets = still waiting) ·
  Balance after · By. Same entry builder as the person panel's record (one implementation, not two).
- Download both views (P1's download recipe).
- Sub-line under the header in plain words, as the mock-up.

## 2. Part B — "Change a balance" (owner ruling O6; FACTS F39, L1, G4)

Only `hr_holidays.group_hr_holidays_user` sees the button (flag from P1's `get_scope`).
- Form (mock-up `adjustOpen`): Employee (from the filtered people), kind, "Add days / Take days away",
  number (step 0.5, > 0), Reason (required), and a one-line preview "Left now N → after M".
- **Add days** = a regular allocation created AS THE REAL USER (name = reason, notes = reason + who) and
  approved with stock `action_approve` (F39). If stock refuses (own allocation, policy-frozen kind), show the
  reason in plain words and where to go instead.
- **Take days away** = a "Balance correction" entry: new model `pb.leave.correction` (employee, leave type,
  days > 0, reason, date, created by; company from the employee; no edit after creation, no delete — it is
  undone by adding days back, which the form offers as "Undo"). It must lower the balance EVERYWHERE the
  balance is read, with one rule:
  1. `pb.timeoff._pb_balance_numbers` subtracts the corrections (so the board, My Leave, P1/P2 numbers follow);
  2. stock readers follow through the existing override point `hr.employee._get_consumed_leaves`
     (precedent: `pb_timeoff/models/rize_policy.py:962-980` adjusts stock's result for settlements) — charge
     the corrected days to the person's allocations of that kind in stock's own order (F15), so
     `virtual_remaining_leaves`, the request validity check and the employee preview all see the lower number.
  Invariants (tests): after a correction, board `left` == stock `remaining_leaves` on today's date for that
  person and kind; a request for more than the corrected balance is refused exactly as if the days had been
  taken; a correction can never exceed what is left (refuse with "Only N days are left to take away");
  corrections on an expired allocation's days are not double-counted with `_pb_expired_parts`; allowed only on
  kinds that require an allocation; a kind in hours converts like py:406-411.
  It appears in the leave record as "Balance correction: <reason>" with the person who made it, and in the
  Year summary under "Changed by HR" (added days positive, corrections negative).
- If, after reading the stock code, charging corrections inside `_get_consumed_leaves` cannot be made exact
  for accrual plans or negative-allowed kinds, refuse corrections on those kinds with a plain sentence and
  report it — never ship a correction that the request check ignores.
- Access rules + record rules for the new model: officers of the companies read; holidays users create;
  nobody writes or unlinks; multi-company rule. A chatter note on the employee is NOT needed; the record is
  the evidence.

## 3. Part C — "Reports" tab (sixth tab; verb `tab_reports`; mock-up `reports`)

One server call `pb.timeoff.get_reports(scope, year)` (officer gate), aggregate reads only (F51), counted
kinds = kinds that require an allocation and are not one-off event kinds (document how "event kind" is told —
if there is no flag, count all allocation kinds and say so):
- Five figures: days taken in <year>, days booked still to come, days left to take, % of this year's leave
  used or booked, days that will expire by <cut-off date> (ruling A3: real rules only; label with the
  configured cut-off, `carry_watch._cutoff_for`).
- "Taken and left, by department": stacked CSS bars (taken, booked, left) with "% used"; departments with
  nothing omitted; "No department" row.
- "Days of leave, month by month": twelve columns for the leave year; a leave across two months is SPLIT by
  its counted days (L14) — use P2's day list for leaves in the year, capped (20,000 leave rows, "partial"
  note); future approved leave in a lighter tone with a legend line.
- "Days by kind of leave": bars, taken + booked.
- "Value of annual leave not yet taken" — ONLY when P1's `can_see_money` is true (ruling O3); the server
  does not send the figures otherwise (test). Per country of work, in that country's contract currency; never
  add across currencies (F40). A day = monthly wage ÷ the structure's `working_days_per_month` (22 when not
  set) — the card says which divisor was used; people without a running contract are counted and named as
  "N people without a contract are not included".
- "Days to use before the cut-off": people with days that really expire (A3), and separately, for kinds with
  only a warning threshold, "above the carry-over warning"; sentence per person as in the mock-up but with
  the true rule and date; "Remind" calls the existing carry watch warning (`carry_watch._warn`) and its log —
  after a reminder the button shows "Reminded on <date>" and is disabled (L15). Cap 50 + "and N more".
- "No break lately": active people with no approved leave day in the last 75 days, nothing booked, and at
  least 4 days of their main kind left; sentence "No day off since <date>. Nothing booked. N days of <kind>
  left."; "Open" → person panel. Joiners with less than 75 days of service are excluded. Cap 50.
- Every card has its empty state (mock-up wording) and the tab has loading / failure states. Each bar and
  column also prints its number (never colour alone). Download: one workbook, one sheet per card (money sheet
  only for those allowed).

## 4. Part D — Overview and the shared line

- Fourth quiet number on Overview: "Days that will expire by <cut-off date>" (same figure as Reports;
  amber when > 0; press → Reports). Grey at zero.
- Ruling A10: when people in scope have no Country of Work, one quiet line on the shared filter line:
  "N people have no Country of Work set; their company's country is used" — pressing it filters to them.

## 5. Part E — Indonesian sweep (ruling A13)

Fill `pb_timeoff/i18n/id_ID.po` for every string on the TIME OFF page, the Holidays screen and the request
drawer that has Vietnamese but no Indonesian (F48 rules; append as text). Report the count before/after.

## 5b. Carried from P3 (rulings A20, A21; do these first)

- A20: the "too many people off" mark on Leave calendar › By person is judged per department (see the
  ledger for the exact rule and tooltip). One grouped read for the month; no per-person queries (R14).
  Test with a fixture that lights it up and one that does not (department of 3 never marks); browser check
  of the amber mark and its tooltip — P3 never saw it on screen.
- A21: Calendar › Leave calendar → press a name → the read-only request dialog shows no Save / Discard.
  Smallest change in pb_hiring; bump its version; re-run its calendar tests; browser check as a plain employee.
- Browser items P3 could not see: the "waiting for <name>, not for you" message as it appears on screen
  after pressing Approve; By person in Vietnamese (dismiss the onboarding overlay first).

## 6. Part F — lessons, checks, close-out

- vi_VN + id_ID for every new string. Learn (R6): anchors `wf-leave-records`, `wf-leave-reports` (reserved);
  lesson L21 and walkthrough `sc_wftime` texts and the practice replica `wftime()` are brought in line with
  the page as it now is (tabs, the request panel) — regenerate content with the repo's generator, restore
  `pb_learn` vi_VN.po if the generator wipes it (known trap), bump `pb_learn`.
- Versions bumped; assets listed (R15).
- Write `TIMEOFF2_CLOSEOUT.md`: every module touched in P1–P5 with its final version; new stored fields and
  the new table; the exact `tools/release.sh` tier and module list for the ONE combined release to all five
  databases (owner rulings O2, O5; "risky" tier if P4 shipped the backfill), upgrade order, per-database
  checks after release (versions, P4 backfill log lines, one browser walk list), rollback note; open owner
  decisions (the P4 pay-readers table; Hong Kong; anything refused in Part B).

## 7. Tests (numbered; report each by name)

Baseline first on a fresh copy (G2).
- T1 Year summary: Left equals Balances for every fixture; totals over all pages; "—" where unmarked.
- T2 Every entry: same builder as the panel (assert one function); paging; newest first.
- T3 Add days: allocation as the real user, approved; payroll manager without the holidays group refused;
  own allocation refused with the plain sentence.
- T4 Take days away: the four invariants of Part B; undo restores every number; hours kind; refused kinds.
- T5 Reports figures on a fixture with known answers (incl. a leave split across two months, a person with
  a real expiry, a kind with only a warning threshold, a joiner excluded from "No break lately").
- T6 Money: figures absent from the payload for an officer without pay rights; two currencies never summed;
  divisor stated; no-contract people counted.
- T7 Remind: writes the carry log once, second press refused/disabled.
- T8 access on every new method and on the correction model (create/read/write/unlink per group, other company).
- T9 foreign pins and suites as P1 T10 + pb_leave_setup, pb_updates, pb_ess_workforce (their balances after
  a correction), carry watch tests.
- T10 translations incl. the sweep. T11 Learn truth tests. T12 performance on the seeded 4,500-people copy:
  Reports and Year summary under 2 s warm; report numbers.
- T13 browser: both records views; add days; take days away and see it in the person's record, on Balances,
  and refused-when-over on the request form (officer and employee); undo; every report card incl. empty
  states by narrowing the scope; Remind; money visible to a pay viewer and absent for an HR-only user;
  download; phone width; console clean.

## 8. Self-review and report

As P1 §8: `TIMEOFF2_P5_REPORT.md` + `TIMEOFF2_CLOSEOUT.md`, feature-scoped commits, summary under 400
words, PAUSE protocol.
