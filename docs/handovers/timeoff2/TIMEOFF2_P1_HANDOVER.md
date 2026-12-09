# TIMEOFF2 P1 — tabs, shared filter line, one balance method, Balances by country, person panel, download

Read first, in this order: `TIMEOFF2_LEDGER.md` (R1–R15, O1–O4, A1–A9, G1–G7 all bind), then
`TIMEOFF2_FACTS.md` sections A, B, G, H, I, K, L (do not re-derive; cite F-numbers), then the mock-up
`docs/design/time-off-poc.html` (functions `filterBar`, `chooser`, `balances`, `balCell`, `segbar`, `person`,
`proj`, `passbook`, `personDrawer` and their CSS are the specification of layout and wording for this phase).
Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2` (branch `timeoff2`).
You do not push, do not release, do not touch the server (R11, R12).

## 0. Scope and binding non-goals

In scope: (A) tab frame + shared filter line; (B) stored country of work + `_pb_ledger_numbers`;
(C) Balances tab; (D) person panel; (E) download; (F) words, lessons, tests.

NOT in this phase (later phases own them — do not start them, do not leave stubs or dead tabs):
the Apply drawer (unchanged apart from being opened from the person panel with the employee prefilled, which
`askAgain`/`openApply` already support — F2), queue card balance context, bulk approve, anything about
holidays, the Leave calendar / Holiday calendar / Leave records / Reports tabs, "Change a balance", money,
the employee portal. The heatmap stays where it is today (on the first tab) until P3a moves it.
No change to `get_board`, `_balances`, `_pb_balance_numbers` outputs (R7, R9).

Hero moment of this phase: HR picks a country and the wide, mostly-irrelevant grid collapses into that
country's few kinds of leave, each cell a small bar that shows taken / booked / waiting / left at a glance.

## 1. Part A — tab frame and shared filter line (`pb_timeoff` only)

- `PbTimeoff` stays the class, file and registered action (F2, F7). Add state `tab` ('overview' | 'balances')
  and `scope {country, department_id, q}`. Tab strip under the header exactly as mock-up `.tabs`
  (labels "Overview", "Balances"; `role="tablist"`, arrow-key movement, visible focus). Only these two tabs
  render in P1.
- "Overview" = today's page content unchanged (quiet numbers, Out today, Approval queue inside the filter
  kit, Absence heatmap) MINUS the Leave balances panel, which becomes the Balances tab. All four `data-coach`
  anchors stay on Overview and literally in `pb_timeoff.xml` (R8). Month switcher + "Apply for" stay in the header.
- Tab memory: last tab per user in localStorage (try/catch), restored on mount; deep link through the
  existing `pbCmd` nonce channel as verbs `tab_overview` / `tab_balances` handled INSIDE PbTimeoff (do not add
  shell actions — the 9-action pin, F7); call `setPlaceSub("pb_workforce","timeoff",<tab>)` on change (F6).
- Shared line (mock-up `filterBar`): "Country of work" chips (optional "All" + one chip per country that has
  people, each with code badge and head-count), "All departments" select, "Find a person" search (debounced
  250 ms). It is TIME OFF's own small control (new component `ScopeLine`), NOT the filter kit and NOT the
  shell `features` (F4, F5). It is shown on both tabs. On Overview the scope narrows the quiet numbers, Out
  today and the queue: add an optional keyword `scope=None` to `get_kpis` and `get_queue_page` (and the
  out-today read) that ANDs a domain onto the existing one; `scope=None` must behave exactly as today (R7).
  The kit's own Department / "Who is asking" filters keep working; both narrow together.
- Server `pb.timeoff.get_scope()` (officer gate): `{countries:[{code,name,people,kinds}], departments:[{id,name}],
  default_country, flags:{can_change_balance, can_see_money}}` for `env.companies`. Countries = distinct values
  of the new stored field (Part B) over active employees; `kinds` = count of active leave types whose
  `_type_country` is that country or empty.
- If only one country has people: preselect it and hide the chips row label noise (one static chip).

## 2. Part B — stored country of work and the one balance method

- B1 (ruling A2). New stored, indexed computed field on `hr.employee` in pb_timeoff:
  `pb_leave_country_id = Many2one('res.country', compute=…, store=True, index=True)` with the SAME order as
  `pb.timeoff._emp_country` (py:109-116): absence policy country → `payroll_country` (map the selection code to
  `res.country` by ISO code) → company country. Correct `@api.depends` on all three sources. Rewrite
  `_emp_country` to return this field's value ONLY if a test proves equality for all three branches;
  otherwise leave `_emp_country` alone and assert equality in the test. No user-visible label needed beyond
  `string="Country of work (leave)"`. This is a NEW STORED FIELD: say so in the report's release notes
  (all databases must be upgraded together).
- B2 (F17, R9). `pb.timeoff._pb_ledger_numbers(emp_ids, type_ids, today=None)` → dict keyed `(emp_id,
  type_id)` with `{given, taken, booked, waiting, left, left_if_waiting, expiring:{date, days} | False,
  unit}`:
  `left` = `_pb_balance_numbers` balance (authority); `taken` = validated leave with
  `request_date_from <= today`; `booked` = validated with `request_date_from > today`; `waiting` = states
  `confirm`, `validate1`; `given` = `left + taken + booked` (so the bar always adds up, including after
  expiry); `left_if_waiting = left − waiting`; `expiring` from stock `get_allocation_data(emp, today)` →
  `closest_allocation_expire / closest_allocation_remaining` (chunks of 200, only when asked via a keyword
  `with_expiry=True`); hour-unit kinds converted like py:406-411. Read_groups only, no per-employee loop
  (R14). Kinds that do not require an allocation return `given=None, left=None` and `taken` for the current
  calendar year.
- B3. Invariant test over the local data and built fixtures: for every (emp, type) on the first 3 pages of
  `_balances`, `ledger.left == cells.balance` and `ledger.taken + ledger.booked == cells.taken`
  (with the expired-part adjustment — if `_pb_balance_numbers`' `taken` is net of expired parts, define the
  split so the equality holds and document the arithmetic in a comment).

## 3. Part C — Balances tab (mock-up `balances`, `balCell`, `segbar`)

- Server `pb.timeoff.get_balances_tab(scope, show='left', chip='', sort='name', offset=0, limit=40)` →
  `{types:[{id,name,color,days_label,counted}], rows:[{employee:{id,name,department,avatar…}, cells:{type_id:
  ledger}}], total, totals:{type_id:{left,taken}}, chips:{low, waiting, expiring, above_warning, none}}`.
  Types = kinds whose `_type_country` is the chosen country or empty, of `env.companies` or shared:
  first those with `requires_allocation` (the "main" kind first: lowest sequence), then kinds without an
  allocation that have at least one approved day this year among the filtered people ("not counted" column,
  cell "N d taken"). `days_label` = "N days a year" where knowable (`pb_ls_days_per_year` / policy
  `annual_days`), "earned days" for earning kinds, "not counted", else empty.
- Country is required here. With "All" selected show the mock-up `chooser` (one card per country: name,
  people, kinds of leave) — no grid.
- Row filters (chips, mock-up wording adjusted by ruling A3): "Everyone", "2 days or less left" (main kind),
  "Has a request waiting", "Has days that expire" (a real expiry date in the next 90 days),
  "Above the carry-over warning" (`left >= pb_carry_cap_days > 0`; hide the chip when no kind of that country
  has a threshold), "Nothing taken this year". Counts on the chips; counts and totals are over the WHOLE
  filtered set, computed server-side (F51), not the page.
- Sort: "Name A–Z", "Least <main kind> left", "Most <main kind> left" (server-side).
- Cell: bold main number + " / given", thin bar (taken solid in the kind's colour, booked same colour at 45%,
  waiting striped amber, rest grey), small line "N waiting" or "N booked"; amber number when showing days left
  and `left <= 2 and given > 0`; `title` = "Given · taken · booked · waiting · left". "Days left / Days taken"
  switch changes the main number. Key row as in the mock-up. Numbers: tabular, one decimal at most, no
  trailing `.0`. Hour kinds show hours with "h".
- Totals row; footer "Showing a–b of N" with Prev/Next (keyboard reachable); page size 40.
- States: loading skeleton rows; "Nobody matches — change the filters above"; "No kinds of leave are set up
  for <country>" with a link to Kinds of leave (the existing `pb_leave_setup` action, only if that module is
  installed — soft check, no dependency); load failure with a "Try again" button.
- Row press / Enter opens the person panel.

## 4. Part D — person panel (mock-up `personDrawer`, `person`)

- A right-hand panel owned by pb_timeoff (do NOT use the shell person drawer; `ownsPersonDrawer` pin, F7).
  Esc and scrim close it; focus returns to the row.
- Server `pb.timeoff.get_person_panel(employee_id, type_id=False, on_date=False)` (officer gate, company
  check): header (name, department, country of work, note "country taken from the company" when it fell
  through to the company — L6), `cards` (one per kind that applies to the person and either requires an
  allocation and has something given/taken, or has days taken this year), `requests` (latest 6: dates, days,
  kind, state label), `record` (entries for `type_id`, default the main kind), `projection`.
- Cards: ring (taken, booked, rest), "N left of M", "T taken · B booked · W waiting", and where a REAL
  expiry exists "N days expire on <date>" (ruling A3). Earned kinds keep their existing earned-so-far wording
  from `pb_leave_setup` only if readable without a new dependency (soft `in env` check).
- "Balance on a date" (F19, ruling A5): kind select + date (today … +12 months). Lines: "Today, after leave
  already taken", each booked request up to the date, stock accrual bonus where the kind is a stock accrual
  plan (`get_allocation_data(emp, date)`), next-year grant only when knowable (policy `annual_days`,
  `pb_ls_earning='yearly'`), expiry only for real rules; anything not knowable → one line "Later changes are
  not shown for this kind of leave". Total line "Left on <date>". Plus "N more would go if the waiting request
  is approved".
- "Leave record · <kind>" (ruling A4, F18): oldest first, columns Date · What happened · Days · Balance after
  · By. Sources: validated allocations classified as policy posting (annual / carry / opening), year
  opening, earning rows (`pb.leave.earning`, soft check), Updates opening balance (soft check; one line
  "Opening balance on <cut-over date>" and, where `taken` > 0, "Taken before <date> (opening balance)"),
  stock accrual, by-hand (name + creator); expired parts ("Days not used in time"); every non-refused leave
  (taken / "Booked · dates" / "Waiting for approval · dates" in brackets, no balance effect). Running
  balance must END at the card's `left` — if the reconstruction cannot reach it, add ONE closing line
  "Earlier changes (no dated record)" with the difference rather than showing a wrong balance, and count how
  often that happens in the report.
- "Apply for" button in the panel header opens the EXISTING apply drawer with the employee prefilled.

## 5. Part E — download

`pb.timeoff.download_balances(scope, chip, sort)` (officer gate) → the F42 dict shape
(`{ok, file_b64, filename, mimetype, rows, total, truncated}`), one sheet: Employee, Department, Country of
work, then per kind "Given / Taken / Booked / Waiting / Left". Cap 10,000 rows, formula-injection guard (reuse
`_xlsx_bytes` / `_set_text` from `pb_filter_kit` if importable, else copy the guard). Client `saveFile`
from `@pb_filter_kit/js/list_table`. File name `leave-balances-<country>-<YYYY-MM-DD>.xlsx`. No "Odoo" in
the workbook (properties included).

## 6. Part F — words, lessons, checks

- Every new string in English, vi_VN and id_ID (R5); test like `test_leavefix_checks.py:280-304` for the new
  entries (non-empty, no "Odoo", placeholders kept).
- Learn (R6): anchors unchanged; add `data-coach="wf-leave-balances"` on the Balances tab button and register
  it in `pb_learn/static/src/anchors.json` as reserved (follow F45's reserved precedent); the practice
  replica's balance panel, if it draws one, follows the move (check `screens.js:2610-2650`); hover-help
  manifest untouched (drawer unchanged). Bump `pb_learn` only if you touch it. If nothing in Learn needed
  changing beyond the anchor, say so in the report.
- Version: `pb_timeoff` → `19.0.1.17.0`; new assets listed (R15).
- Accessibility: contrast ≥ 4.5:1 for text, the bar is never the only carrier of a number (numbers always
  printed), all controls keyboard reachable, `prefers-reduced-motion` respected, phone width (≈400px) usable:
  the grid scrolls inside its own container, the page body never scrolls sideways.

## 7. Tests (numbered; all must be reported by name with pass/fail)

Baseline first (G2): fresh copy of `sf_t2_base`, run the F10 command BEFORE any change, keep the failing names.
- T1 `get_board`, `_balances(0)`, `_pb_balance_numbers` outputs byte-equal before/after on the same DB copy.
- T2 ledger invariant (B3) on fixtures: plain allocation; expired allocation with part used; future-dated
  allocation; approved past leave; approved future leave; waiting leave; second-approval leave; refused leave
  ignored; hour-unit kind; kind without allocation.
- T3 stored country field: three branches + recompute when `payroll_country`, company country or absence
  policy changes; equals `_emp_country`.
- T4 `get_scope`: only countries with people; company scoping (a second company's people invisible when not
  in `env.companies`).
- T5 `get_balances_tab`: types of country X exclude a kind of country Y and include a kind with no country;
  each chip returns exactly the expected fixture people; totals equal the sum over ALL pages; sort orders;
  paging; "All" country returns no grid payload.
- T6 `get_queue_page(scope=None)` and `get_kpis(scope=None)` equal today's results; with a country scope they
  narrow correctly.
- T7 person panel: record's running balance ends at `left` for each fixture; projection lines for a booked
  request and for an unknowable kind; an employee of another company is refused.
- T8 access: a user outside the officer tuple is refused on every new method; payroll manager without the
  holidays group passes the reads.
- T9 download: opens with openpyxl, headers, a cell starting with "=" is stored as text, no "Odoo".
- T10 foreign pins: `pb_mission/tests/test_static.py`, `pb_wf_kit/tests/test_p3a_embedding.py`,
  `pb_schedule/tests/test_sidebar.py`, `pb_learn/tests/test_anchor_registry.py`, `pb_updates` test_updates_p4,
  `pb_leave_setup` suite — same names failing before and after, nothing new.
- T11 translations: every new msgid present in both `.po` files, parse with the server's `PoFileReader`,
  `msgfmt --check-format`.
- T12 performance: on a local copy seeded to at least 1,000 active people (use the existing demo generator
  if one fits — FACTS/handovers `DEMO_SEED_GUIDE.md` — or a test-only bulk fixture), `get_balances_tab` first
  page under 1.5 s warm and query count independent of the number of people on the page. Report the numbers.
- T13 browser (local server on a private port, a copy DB, Chrome): both tabs; country switch; each chip;
  sort; paging; days left/taken switch; person panel open/close by mouse and keyboard; kind + date change;
  download; "Apply for" from the panel prefilled; reload keeps the tab; phone width; console clean. Delete
  screenshots afterwards (public repo).

## 8. Self-review and report

After the tests, review your own diff against this handover and the ledger (R1–R15) line by line, fix what
you find, then write `docs/handovers/timeoff2/TIMEOFF2_P1_REPORT.md`: what was built (files), every
deviation from this handover with the reason, T1–T13 results by name, before/after failing-test names,
performance numbers, how often the "Earlier changes" closing line was needed, new gotchas (append them to the
ledger as G8…), release notes for the eventual combined release (modules + versions, new stored field,
upgrade order, asset refresh), and "Open questions for the architect". Commit code and docs in feature-scoped
commits (R11). Final message to me: under 400 words — commits, test totals, deviations, open questions.
If you hit a usage limit or are told PAUSE: finish the current step, one WIP commit with explicit paths, add
"Where I stopped" to the report, end with PAUSED.
