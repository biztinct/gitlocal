# RIZECALL P1: hiring currency and typed exchange rates

Read `RIZECALL_LEDGER.md` first; its rules bind you. Work only in this worktree. All line numbers are from commit 5a7758e6c.

## Goal

A company picks the currency it hires in (for example US dollars). New roles start in it. Beside each amount the hiring team also sees about how much that is in the other currency, at a rate an administrator typed, with the rate's date.

A company that sets nothing must see no change at all.

## Verified facts (do not work these out again)

- `pb.hiring.requisition.currency_id` defaults to the company currency: `pb_hiring/models/requisition.py:166-168`. The guided screen sets the same default in `role_studio.py:595` (`blank`) and `:1353-1354` (`save`). `budget_check` falls back to it at `:1072`.
- `_read_budget` (`requisition.py:338-396`, extended in `requests_p3.py:1125-1152`) returns "unknown" when the role's currency differs from the budget's. "Over by" is `budget_cost - remaining` in THREE places: `requisition.py` about 427, `role_studio.py` `budget_check`, and the note in `_read_budget`.
- `budget_confirmed` is in the ROLE's currency, department budgets are in `pb.budget.line.currency_id`.
- Sign-off facts: `requisition_approval.py:80-95` hands the route a bare number, `budget_cost`, with only a unit label. A route limit written for one currency would misread another.
- Expected pay: `board_p1.py` `_pb_expected_currency` and `get_candidate` (`money` dict); shared view in `facade_p4.py:470-472`; drawn in `hiring_board_p1.xml:322`. Offers: `hiring_board.xml:1186-1211`.
- Currency choices on the guided screen are the active currencies: `role_studio.py:522`. Inactive ones are refused at `:1157-1159`. A country's currency is often inactive.
- Set-up card to copy end to end: Countries. Server `facade_f2.py:194-239` (read), `:327-382` (save), `:495-519` (`get_setup`); permission `_require_write()` in `pb_hiring.py:135`; screen `static/src/js/hiring_f2.js`, `static/src/xml/hiring_f2.xml`, `static/src/scss/hiring_f2.scss`; saving with Undo is `call(verb, payload, {undo})` in `hiring_setup.js`.
- Step 2 of the guided screen: `StepSignoff` in `role_studio_steps.js:293`, template `role_studio.xml:232-350`.
- Manifest version today: 19.0.2.41.0. There is no existing conversion anywhere in `pb_hiring`.

## Build

### 1. Data: new file `pb_hiring/models/hiring_money.py`

- `res.company.pb_hiring_currency_id` (res.currency, may be empty). Empty means the company currency.
- Model `pb.hiring.rate`: `company_id`, `base_currency_id`, `currency_id`, `date_from`, `units` (how many of `currency_id` one unit of the base buys; high-precision float). One row per company, base, currency and date. `units` must be above zero and finite; base and currency differ. Readable by recruiters of the company (record rule by company, like the others in `pb_hiring_security.xml`); written only through the verbs below.
- Abstract model `pb.hiring.money`:
  - `hiring_currency(company)`.
  - `about(amount, src, dst, company, on=None)` returns `{known, amount, currency, date}`. It goes through the company's hiring currency: newest row with `date_from` on or before `on` (default today) for each side. Same currency: known, same amount, no date. Any side without a row: `known: False`. NEVER fall back to 1. Round to the target currency. `date` is the older of the two row dates.
  - Comment at the top saying why the shared rate table is not used (ledger RD3).

### 2. Set-up card "Currency and rates" in Hiring set-up, right after Countries

- Line 1: "Hiring currency": a select. Help line: "New roles start in this currency. Roles already open keep theirs."
- Line 2: "Rates from" a date (default today), then one row per currency: `1 USD = [ 16,500 ] IDR`. Rows: the company currency, the currency of every country on the Countries card, and any added with "Add a currency". One primary button "Save rates". Saving stores the whole set for that date in one go; saving again for the same date replaces it. An empty box means "no rate" and is allowed.
- Under it: "Used only for the 'about' amounts and budget checks in Hiring. Payroll and finance reports are not affected."
- When a listed currency is not switched on, its row says "Not in use yet" with a "Switch on" button. Only ever switch on, never off.
- "Last saved by <name> on <date>" and a folded list of earlier dates.
- Chip: "Rates missing" (amber) when a needed currency has no rate, "Check the rates" (amber) when the newest set is more than 90 days old, otherwise "Up to date" (ok).
- Verbs on `pb.hiring` `act`: `currency_set`, `rates_save`, `currency_switch_on`. All start with `_require_write()`. `currency_set` and `rates_save` return what is needed for Undo. Refuse zero, negative, non-number and future dates more than one year ahead, each with one plain sentence that names the currency.
- Recruiters see the card read only.

### 3. Defaults

- New roles take `hiring_currency(company)` in the field default, `blank()`, `save()`, `budget_check()` and the public hiring request page. Existing roles are not touched. No migration.

### 4. Budget check and sign-off

- When the role's currency differs from the budget's and a rate is known: convert the asked amount into the budget currency and answer "within" or "over" as today. The note adds "Worked out at the rate of <date>." All three "over by" sums use the converted amount. No rate: today's "unknown" answer, with "Type a rate in Hiring set-up to compare them." added.
- `requests_p3._read_budget` keeps comparing expected with confirmed in the role's own currency.
- Replace the "NO CONVERSION, EVER" comment with one that says what is now true and why a missing rate must still answer "unknown".
- The sign-off fact `budget_cost`: when the role's currency differs from the company currency and a rate is known, the value is the amount in the company currency and the unit is the company currency. With no rate, also set the value so that the request cannot pass under a limit by accident: look at how the route engine treats a missing value in `biz_approval_workflow` and pick the result that sends it to MORE people, not fewer. Say in your report what you chose and why. The stored revision values do not change.

### 5. "About" amounts (read only)

Show one quiet line under or beside the real amount, worded "About Rp 9,900,000 (rate of 16 Dec 2026)", never replacing it:
- Guided screen step 2 and its summary: role currency to the country's currency, live as the cost is typed. Send rates with the options; do not call the server on each key.
- Role page money box: same.
- Candidate's expected pay (recruiter view and shared view): to the hiring currency.
- Offer monthly and yearly totals: to the hiring currency.
Whoever cannot see an amount today must not receive its "about" amount either: add it inside the same condition on the server. Never show "about" amounts to a candidate, on the careers page, in an offer letter or in any email. Nothing shows when the two currencies are the same or no rate is known.

### 6. Housekeeping

Version 19.0.2.42.0. Add new files to the manifest, to `models/__init__.py` (after `facade_f2`, before `role_studio`), to access rules, and to the source gates that list files by name (`tests/test_hiring.py:549-621`).

## Do not touch

`res.currency.rate`; any module other than `pb_hiring`; offer currency rules (`offer.py:212-243`); anything about worldwide roles (next phase); the markup order of `pb_hiring.RoleDetails` (other modules extend it by xpath).

## Tests: new `pb_hiring/tests/test_hiring_money.py`, tag `rizecall_p1`

1. Nothing set: a new role takes the company currency, budget answers and sign-off facts equal today's.
2. Hiring currency USD: new role is USD through the model, the guided screen and the public request page. An existing role keeps its own.
3. `about`: direct, reverse, and through the base; picks the newest row on or before the date; ignores later rows; unknown on a missing side; never 1.
4. Budget: USD role against a VND budget, within and over, with correct "over by" in VND in all three places; unknown without a rate.
5. Sign-off fact in company currency with a rate; the safe choice without one.
6. Verbs: recruiter and plain employee refused, talent lead allowed; bad values refused; same-date save replaces; undo restores; another company's rates neither read nor used.
7. Switch on activates and never deactivates.
8. `res.currency.rate` row count is unchanged by every verb.
9. A person without access to the money gets no "about" key in any payload.
10. Static: no vendor name, every new string is in both `.po` files with its comment lines.

You cannot reach the database from your sandbox. Check syntax with `python3 -m py_compile`, `node --check` and an XML parse. The orchestrator runs the tests.

## Report back (300 words at most)

Files changed, what you checked, the sign-off choice in section 4, anything you left out or were unsure about.
