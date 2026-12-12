# TIMEOFF2 P2 — the request panel (HR drawer + employee form), queue context, approve several at once

Read first: `TIMEOFF2_LEDGER.md` (all rules, rulings incl. O5–O7, gotchas), `TIMEOFF2_P1_REPORT.md` (what P1
actually built: method names, files, deviations — P1's names win over the names written here), then
`TIMEOFF2_FACTS.md` sections C, F, G, I and gaps L10, L11, L16, then the mock-up
`docs/design/time-off-poc.html` (functions `applyOpen`, `apCalc`, `apRender`, `reqCard`, the `bulk` action
and the "View as: Employee" page are the specification of layout and wording).
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2` (branch `timeoff2`). No push, no
release, no server (R11, R12). Another session is changing `biz_approval_workflow` / `pb_approval_config`
(F49): rebase on `origin/19.1` before every commit and re-run the approval tests after each rebase.

## 0. Scope and binding non-goals

In scope: (A) one shared request builder + day counter; (B) officer preview; (C) the "Apply for" drawer;
(D) the employee's own request form; (E) balance and team context on queue cards; (F) approve several at once;
(G) words, lessons, tests.

NOT in this phase: holidays by country (the panel reads the SAME calendar stock reads today — L7; P3 changes
the data, not this code), "Next holidays" card, Leave calendar, Holiday calendar, Leave records, Reports,
"Change a balance", money. No change to how a leave is approved, counted or stored: `number_of_days` stays
stock's number (F20, F21). No new approval rules.

Hero moment: while HR (or the employee) moves the dates, the panel on the right re-counts instantly — what
they have, what this takes, what is left, which days were skipped and why, and who else is away.

## 1. Part A — shared builder and day counter (on `pb.timeoff`; FACTS F22, F23, plan note 2)

- Move the unit/period logic of `pb.ess.workforce._leave_vals` (ess_workforce.py:656-733) into a shared
  method on `pb.timeoff` (e.g. `_pb_request_vals(employee, leave_type, date_from, date_to, period_from=None,
  period_to=None, hour_from=None, hour_to=None)`); `_leave_vals` becomes a thin caller that keeps its own
  employee/type guards. **Parity test:** for every case in the existing ESS tests the produced vals are
  identical before and after.
- `pb.timeoff._pb_count_days(employee, leave_type, vals)` → `{days, unit, counted:[date…], skipped:[{date,
  reason:'weekend'|'holiday'|'own_leave', name}]}`: `days` is read from `hr.leave.new(vals).number_of_days`
  (authoritative); the day list is built as F22 describes (employee's calendar for the date,
  `_list_work_time_per_day` with and without leaves, global rows named, own leave = resource rows with
  `holiday_id`). **Invariant test:** counted days (with half-day adjustments) == `days` for day and half-day
  kinds across weekends, a holiday, a half day at each end, a person on a timezone-copy calendar.
- Never sudo-create anything here: `new()` only.

## 2. Part B — officer preview

`pb.timeoff.preview_request(employee_id, type_id, date_from, date_to, period_from=False, period_to=False,
hour_from=False, hour_to=False, again_of=False)` (officer gate, company check, read-only) →
`{ok, error, days, unit, days_label, range_label, skipped, ledger:{given, taken, booked, waiting, left},
left_after, left_if_waiting_after, short_by, counted_kind (False = "not counted, reduces pay" wording),
clash:{dates, kind} | False, team:[{name, dates, state_label}], team_warn (>= 2 people),
approver_label, needs_document, expiry_note, blocked, block_reason}`.
- `ledger` from P1's `_pb_ledger_numbers` (R9). `left_after = left − days`;
  `left_if_waiting_after = left_after − waiting`.
- `blocked` / `block_reason` must predict what the real create would do: run the same checks the create
  runs (stock `_check_validity`, our policy validation `_pb_validate_policy`, country mismatch) on the `new()`
  record inside a savepoint that is always rolled back, and translate the UserError text into the panel. If a
  check cannot be run without creating, say so in the report and leave it to the create error.
- `clash` = the employee's own non-refused leave overlapping the dates (excluding `again_of`).
- `team` = other active employees of the same department, same companies, with leave in states confirm /
  validate1 / validate overlapping the dates; names + dates + "approved"/"waiting". Cap 8 + "and N more".
- `approver_label` (L10): if the company's leave runs through the approval engine, the first step's seat
  names from the engine preview read under sudo AFTER the officer gate (read-only); else by the kind's
  `leave_validation_type` ("their manager <name>", "the HR team", "their manager, then HR", "nobody — approved
  at once"). Unknown → omit the line. Never invent a name.
- `expiry_note` only from real rules (ruling A3).

## 3. Part C — the "Apply for" drawer (mock-up `applyOpen` / `apRender`)

- Two columns: form left, live panel right (stacked on narrow screens). Keep the hover-help contract (F46):
  either keep the class names and the labels "Apply for", "Employee", "Leave type", "From", "To", "Note",
  "File leave", "Cancel" as single text nodes, or update `pb_timeoff/learn_manifest.py`, both `.po` files and
  the Learn content in this phase. Keep `cmd.name === "apply"` handling and the `again_of` ("Ask again") path.
- Leave type becomes cards: one per kind from the existing `_apply_types` for the chosen employee, each with
  the kind's colour dot, days left (from the ledger; "–" and "unpaid" for not-counted kinds) and
  "· N waiting". Line under: "Only leave for people working in <country> is shown." Before an employee is
  chosen: "Choose the employee first. The leave types follow their country of work."
- Units (F23): half-day kinds show "First day: afternoon only" / "Last day: morning only" (single day:
  Full day / Morning / Afternoon); hour kinds show From/To times on one day; day kinds show neither.
  `apply_on_behalf` gains OPTIONAL keywords `period_from, period_to, hour_from, hour_to, attachment_ids`
  through Part A's builder; called without them it behaves exactly as today (R7).
- Documents: when the kind needs one, show "A document is needed for this kind of leave." with
  "Choose a file" (photo or PDF, up to 10 MB each, up to 5 — same limits and server checks as the employee
  form; reuse its validation, do not write a second one). If the drawer already has a file control, restyle it.
- Live panel = `preview_request`, debounced 250 ms, cancelled when stale; skeleton while loading; every
  server `error` shown in the panel in plain words. Content exactly as the mock-up: big "N days left after
  this request" (red when negative), the bar (taken / booked / this request), the steps table (Given this
  year · Already taken · Booked, not yet taken · Available now · This request · Left after this request ·
  Still waiting for approval · Left if that is approved too), short-by message ("You can still file it; N days
  would be unpaid." ONLY if the server says the create is allowed; otherwise the block reason), the days-counted
  card with each skipped day and its reason, the clash message (blocks "File leave"), the "Also away from
  <department>" card with the team warning, the approver line.
- Footer: summary "N days of <kind> for <name>", "Cancel", "File leave" (disabled while loading, on clash,
  on 0 days, on `blocked`). Success toast keeps today's wording ("Leave filed — pending approval.").

## 4. Part D — the employee's own form (`/my/work/leave`, pb_ess_workforce)

- `preview_leave` (F14) is extended ADDITIVELY: existing keys unchanged; new keys `skipped`, `ledger`,
  `left_if_waiting_after`, `clash`, `team`, `approver_label`. Built on Parts A/B helpers (pb_ess_workforce
  already depends on pb_timeoff).
- **Owner ruling O7:** the employee sees teammates' NAMES and DATES, never the kind of leave or the reason.
  Server-side: same department, active, approved leave only, read under sudo but returning ONLY `{name,
  dates}`; cap 8. No link, no avatar click-through. Add a test that no kind, note or state leaks.
- Form layout per the mock-up's employee view: kind cards with days left, the live panel under/beside the
  form, skipped days named, clash blocks "Send for approval", short-by wording for employees ("Shorten the
  dates, or ask HR about unpaid leave."). Existing behaviours stay: Withdraw, Cancel with reason, Add a
  document, Ask again, the earned-so-far lines from pb_leave_setup, hour and half-day controls.
- Portal templates are server-rendered QWeb + small JS: follow the page's existing pattern; vi_VN + id_ID.

## 5. Part E — context on queue cards (mock-up `reqCard`)

`get_queue_page` rows gain an additive `ctx` for rows still waiting: `{left, after, counted_kind, team_names,
team_count}` computed for the whole page in batch (one ledger call, one overlap read) — no per-row calls
(R14). Card shows the chip "N left now · M after this" (red when negative; "Unpaid · reduces pay" for
not-counted kinds) and "N others in <department> off then: names" (amber from 2) or "Nobody else in
<department> is off then".

## 6. Part F — approve several at once (FACTS F36, F37, L11)

- `pb.timeoff.act_many(leave_ids)`: officer gate; at most 50; each leave in its own savepoint through the
  SAME `action_approve` path as `act` (so engine-managed leave goes through `decide` with seat and
  independence rules); never sudo; respects the `leave` process's `bulk_ok` when the engine manages the
  company; returns `[{id, ok, state, state_label, error}]`.
- Screen: a tick box on each card the user can approve; header button "Approve N selected"; after the call
  one message "N approved" / "N approved, M need you to open them" with the reasons listed per person; the
  queue and the quiet numbers refresh. Shift-click selects a range; "Select all on this page" in the header.
  Refuse stays one at a time (a reason is required).

## 7. Part G — words, lessons, checks

vi_VN + id_ID for every new string (R5). Learn (R6): hover-help manifest for the drawer; lesson L21 steps
and the practice replica `wftime()` if the drawer or queue card they describe changed; bump `pb_learn` if
touched. Versions: `pb_timeoff` minor bump, `pb_ess_workforce` minor bump; assets listed (R15).

## 8. Tests (numbered; report each by name)

Baseline first on a fresh copy (G2).
- T0 (carried from P1's open question 1) seed the kept copy `tf2_p1_seed` (or a copy of it) to at least
  4,500 active people in ONE country and measure the Balances first page, the chip counts and the totals.
  Target under 1.5 s warm. If it is slower, fix it in this phase (SQL/read_group, cached totals keyed on the
  scope, or totals loaded after the rows) and report before/after numbers. Also add the stable tie-breaker
  of ruling A12 to the "out today" read and to the Balances name sort.
- T1 builder parity (Part A) on all existing ESS cases; T2 day-count invariant cases (Part A).
- T3 `preview_request`: enough balance; short; not-counted kind; waiting request present; clash; team of 0,
  1, 3 and 10; half days; hour kind; kind of another country refused; other-company employee refused;
  predicted `blocked` equals what `apply_on_behalf` then does, for at least: over balance on a kind that does
  not allow it, policy max-days rule, clash.
- T4 `apply_on_behalf` without the new keywords == before (stored leave identical); with half-day and hour
  keywords stores the same leave the employee form would.
- T5 employee preview: old keys unchanged; team returns names + dates only (assert the JSON has no kind,
  note, state, id); different department colleague not listed; waiting leave of a colleague not listed.
- T6 queue `ctx` equals `preview`-style numbers for each row; one query batch regardless of page size.
- T7 `act_many`: plain company (stock approve); engine-managed company (seat required, a leave the user
  holds no seat on comes back `ok: False` with the reason and stays unchanged); second-approval kind moves to
  "Second approval"; 51 ids refused; a non-officer refused; one failing row does not undo the others.
- T8 foreign pins and suites as P1 T10, plus `pb_ess_workforce`, `pb_leave_setup` portal tests,
  `biz_approval_workflow` / `pb_approval_config` leave tests.
- T9 translations as P1 T11. T10 Learn truth test (`learnrev` tag) for the drawer manifest.
- T11 browser, officer: drawer from the header, from a person panel, from "Ask again"; each unit kind; dates
  across a weekend and a holiday; clash; short; team warning; document needed; file; bulk approve incl. a
  mixed result; keyboard only; phone width; console clean.
- T12 browser, employee (portal login on the local copy): the form with the panel; names shown, no kinds;
  send for approval; withdraw; phone width.

## 9. Self-review and report

As P1 §8: `TIMEOFF2_P2_REPORT.md`, feature-scoped commits, summary under 400 words, PAUSE protocol.
