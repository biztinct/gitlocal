# CLIENTSETUP GUIDED — stage 5: PAY

Owner instruction 25 December 2026: finish every remaining stage in the agreed order, then ask
before release. Route Fable + Codex.
Read first: the S1, S1B, S2, S3, S4 handovers in this folder (the pack contract and every standing
rule still bind), then `CLIENTSETUP_GUIDED_S5_FACTS.md` (verified facts with file:line — trust
it, but re-read the code you call; its section 7 lists what was not verified), then the ledger.
Do not commit, push or deploy. Do not start other agents.

Standing rules, repeated: the word "Odoo" never appears in a user-visible string; very easy
English for someone new to payroll; a generic example that matches what the setting can really
do; no customer names; Lucide icons, no emoji; premium Payobook look reusing the stage 2–4
table control and styles; every new or changed user-visible string gets `vi_VN.po` and `id_ID.po`
entries with matching placeholders, in the same task; the server decides every permission; packs
use the signed-in administrator's own rights and the owning module's own save service, never a
direct write; nothing reaches a setting until the administrator presses Confirm and save to
settings; read back, roll back on mismatch; undo only while the current value equals what was
saved; every acknowledgement tick is enforced on the server and keeps the row out of "save all";
a review opened by someone without settings rights shows rows read-only and never raises; pack
messages contain no "_" or technical names; values validated by the pack first; never shadow `_`.
Pay-specific: money is always shown with the scheme's own currency; never add or compare amounts
across schemes; a pack never creates a pay scheme, never touches formulas, components, mappings
or statutory rates, never switches on the part-month switch (facts 1.4/4.2), never changes
`payroll_basis`, `application_data_enabled` or `application_effective_from`; bank account
numbers are never typed into onboarding answers.

## 1. Decisions (study recommendations taken under the owner's "continue" instruction; listed for the owner in the final report)

Q1 closing day is asked as a date for the team, with the tick/sentence "This is a date for your
team. It does not lock payroll."; Q2 the Payroll calendar months are filled from the payday and
closing-day answers so both calendars agree; Q3 the pay-change alert stays one number for the
whole site, with a tick when there is more than one company; Q4 a tick is enough for tax-year
month and normal days on a scheme in use; Q5 remove two-weekly pay from examples and choices;
Q6 hide the accounting questions (PY-23, and NS-20 as a bundle); Q7 PY-16 asks only for a bank
account nickname and says bank numbers are entered by finance when a payment file is prepared;
Q8/Q9 no pay-review-limits screen and no normal-hours setting in this stage (reword AT-06 to days
only; PY-27 stays a note).

## 2. What to build (facts §3 is the design; §6 the order)

| Task | Contents |
|---|---|
| 1 | Clean-up (facts §6 row 1): correct every review link in facts 4.3 (add short names in `_setting_names`); reword every example/hint in facts 4.1; retire NS-12 → PY-13, OP-17 and OP-19 → PY-20, OP-23 → PY-28; hide PY-23 and NS-20; move AT-06 to `area_pay`; PY-07 and PY-20 say "not overtime"; question bank, check scripts, migration. **P2** company values: `pay_change_alert` (PY-12, 0–100 %, "off" allowed, tick when more than one company) and `other_name_account` (OP-16; tick with the real count of people affected; payroll manager right). **P1**: lift a shared scheme-calendar base out of `Payday` without weakening it; `pay_closing_day` (PY-03: all three cut-off rules, its own days-before field, late changes choice; never send `payment`); PY-02 names the scheme it is for; both refuse with no draft, two drafts, or a scheme that has payslips. |
| 2 | **P3** `SchemeRows` base (one row per pay scheme of THIS company: name, country, currency, Live/Draft): `tax_year_start` (PY-19 reworded to "Which month does your tax year start?"; the rest of PY-19 stays for the implementer with the corrected link; the service's own warning becomes the tick; `confirmed=True` only when ticked on the server; `{'unchanged': True}` is a match) and `normal_days` (AT-06: calendar days or a fixed number of days above 0; send only the two fields; read the stamp immediately before each scheme's save, one scheme at a time, all in one savepoint; tick on a live scheme "This pay scheme is in use. The next pay run will use the new answer."). **P4** `pay_month_dates` (PY-04): suggested dates from the PY-02/PY-03 answers (holiday-aware), `build_year` then `save_month`; pay date not before closing date checked by the pack; closed months fixed; with two schemes the client picks which scheme's dates to show; add the small `remove_month` service with tests in the owning module so undo can remove only the months this save made (permission-gated, refuses a month that is closed or has a pay run); reminders switch left alone, tick only when reminders are on. Write the missing tests for `build_year`/`save_month`. |
| 3 | Screens for all of the above on the client page and the administrator review (reuse the per-row table), "asked later" items per facts §3, all translations, client-page and HOOT tests. |

Tests for every pack (facts §5): choices and bounds from the real setting; clean refuses with a
plain sentence; save + read back; rollback on forced mismatch; undo and refusals; ticks required
server-side; an administrator who is not the superuser; an analyst can open the review; a second
company untouched; two schemes in two currencies; old stored answers still readable.

Housekeeping: version bumps per task with migrations where data changes; ledger rows continue;
bump any other module you must touch and say why (behaviour for existing callers unchanged). You
cannot run database tests in your sandbox; write them and run every offline check you can. Stop
after each task and report in at most 300 words.
