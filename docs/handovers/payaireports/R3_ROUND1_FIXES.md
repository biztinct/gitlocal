# R3 — fixes, round 1 (independent attack + orchestrator's reading)

Same rules and scope as `R3_MEASURES_ENGINE.md`. The orchestrator changed `report_access.py`
(read it again): every `rk_*` method is now `@api.private`; domains are joined with `Domain.AND`;
the company filter keeps payslips with no company through their employee's company; new
`rk_scheme_facts(schemes)` returns `{id: {id, name, currency, decimals, country, country_code}}`.
You still may not edit that file. Fix every item, add a test for each, do not commit.

Blockers
1. Groups are keyed by LABEL (`report_measures.py:71,73,79`; `assemble.py:52`): two people or two
   departments with the same name are merged. Key every group by record id (`(id, label)` pairs
   through to assemble); on display, tell equal labels apart by adding the company name in
   brackets for departments/jobs and the employee's department for people (caller-side labels).
2. `overtime_pay` (`report_measures.py:206`) counts every allowance (category `ALW`). Count only
   overtime lines: category code in ('OT', 'OVERTIME') or the rule/line code starting with 'OT';
   apply `pb_counts_in_totals()` so detail lines are not counted twice. Note in the catalogue label
   help that it is "pay for extra hours".
3. Scheme reads: a Payroll Manager without a formula role cannot read `hr.formula.config`, so
   `scheme.name`, `scheme.currency_id`, `scheme.country_id` raise. Never touch a scheme record's
   fields directly: resolve the scheme (existing helpers), then use `self.rk_scheme_facts(schemes)`
   once per batch and work with the returned dicts everywhere (`_observation`, `_matches`,
   `_company_country`, money). `_sc_money` must not be called with a scheme record. Test with a
   manager who lacks the formula groups and payslips that have schemes.

Should fix
4. Payslip with no company and no scheme: currency = the EMPLOYEE's company currency, never the
   asker's current company (`report_measures.py:62`).
5. `overtime_hours`: not money — no currency, decimals 2 (catalogue format `number`); worked-day
   codes: any code starting with 'OT' plus 'OVERTIME'.
6. Leave and attendance: a person who cannot read other people's rows (no HR/time-off officer or
   attendance officer role — check with `self.env['hr.leave'].has_access('read')` is not enough;
   use the group checks the existing PayAI topics use, `payroll_data_query.py:409-505`) gets a
   refusal through `ReportAccessRefused` ("I can only show company-wide leave to HR or payroll
   roles."), never their own rows presented as the company figure.
7. Charts and time: a time dimension is always shown in time order with EVERY bucket of the period
   (empty months as zero for counts and sums; gaps for averages); `top` never applies to a time
   dimension; two group-bys of which one is time → one series per other-dimension value (top 6 +
   "Other"), line or stacked bar; pie/donut refused for averages and for time (replace with the
   default + note).
8. Applicants: include archived applicants (`active_test=False`) — refused candidates are still
   applications received in the period.
9. `title_hint` is ignored (never validated, never copied); a plan is not refused because of it.
10. Headcount at a past date: count people whose start date is on or before the date (missing start
    date → use `create_date`), and who had not left by then (`departure_date` empty or after it) —
    for archived people with no departure date use `write_date` as the leaving date. `this_month`
    and other running periods end today, not at the month end.
11. `contract_wage` is "now": its subtitle/as-at says so and it ignores the plan's period; refuse
    `compare` for it with a note.
12. Wording (rules R2): `as_at` and subtitles use long local dates and 12-hour times in the asker's
    language ("29 December 2026, 7:30 pm"), never ISO; chart choices are never shown by key; "a
    company you cannot open" becomes "a company that is not selected at the top of the screen" when
    the company is allowed but not ticked.
13. Catalogue labels must be extractable: wrap them where they are defined with a no-op marker the
    models re-declare through `_()` literals (a `_labels()` method on the engine returning
    `{key: self.env._('…literal…')}`), tested for completeness against the catalogue.
14. `drill` says when it stopped at 200 rows (`{'rows': […], 'more': true}`).
15. `test_static.py`: also forbid in providers `search_count`, `_search`, `search_fetch`, `.read(`,
    `filtered_domain`, `with_env`, `env(`, `with_company`, `allowed_company_ids`, `_cr`, `getattr(`
    on env models; and run the brand-word check on every file of the module.
16. Add the six Odoo tests: manager without a formula role (schemes, one payslip of another
    company); same-named employees and same-named departments in two companies; overtime with an
    allowance line and detail lines, VND part hours; "Who sees what" limits (skip cleanly when
    `pb.group.visibility` is absent) through `build` and `drill`; two companies allowed, one
    ticked, plus a payslip with no company; each `rk_*` method refused over RPC
    (`odoo.service.model.get_public_method` raises).

Not doing now (owner's parked decision, do not implement): a smallest group size for pay figures.

Report back (300 words or fewer): each item with its test name; offline test count.
