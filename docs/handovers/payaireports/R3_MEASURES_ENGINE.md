# R3 — `pb_payai_reports`: measures, plans and the figure engine

You are a worker. Read first: `docs/handovers/payaireports/FACTS.md` (rules R1–R7 bind you),
`DESIGN.md` sections 1, 2 and 6, then:
- `pb_payai_reports/models/report_access.py` — the access kernel, written by the orchestrator.
  **You may not edit it.** Every read of business data goes through `rk_search`,
  `rk_read_group`, `rk_count`; filters through `rk_filters` / `rk_filter_domain`; person-level pay
  through `rk_check_person_grouping`; every provider call is wrapped in `rk_guard`.
- `pb_payroll_ai_insights/models/payroll_data_query.py` — today's 16 topics. Lines 798-826
  (headcount), 916-1000 (payroll cost: scheme, country, currency — currency is part of the key,
  two currencies are NEVER added), 603-704 (`_sc_*` helpers: scheme of an employee/payslip, money).
  Gross / deductions / net / employer cost of payslips come ONLY from `pb_pay_totals()`
  (`om_hr_payroll/models/pay_bands.py:91,195`) — never from rule categories or raw line sums.
- `biz_report_kit/kit/contract.py` and `kit/demo.py` — the report document you must produce.

## Goal

A new module `pb_payai_reports` (depends: `pb_payroll_ai_insights`, `pb_payai_actions`,
`biz_report_kit`; version 19.0.1.0.0) whose engine turns a validated PLAN into a report document
(figures + datasets + blocks) computed in Python under the asker's access. No AI in this phase, no
screens. The AI later only writes a plan and wording; it never supplies a number.

## Files in scope (create; `report_access.py` exists — leave it)

```
pb_payai_reports/__init__.py  __manifest__.py
pb_payai_reports/models/__init__.py
pb_payai_reports/reports/__init__.py
pb_payai_reports/reports/catalogue.py   plain Python, no odoo import: MEASURES, DIMENSIONS, describe()
pb_payai_reports/reports/plan.py        plain Python: validate_plan(plan, catalogue, today) -> plan | PlanError(messages, suggestions)
pb_payai_reports/reports/periods.py     plain Python: period parsing, buckets (month/quarter/year), previous period, same period last year
pb_payai_reports/reports/assemble.py    plain Python: rows -> figures/datasets/blocks (shares, changes, totals, top-N, currency split, titles from templates)
pb_payai_reports/models/report_measures.py   AbstractModel `pb.payai.report.measures`: one provider method per measure, `_rows(measure, group_by, period, clean_filters)`
pb_payai_reports/models/report_engine.py     AbstractModel `pb.payai.report.engine`: `build(plan) -> {'doc': …, 'notes': […], 'log': …}`, `drill(source) -> rows`, `catalogue_for_asker()`
pb_payai_reports/security/ir.model.access.csv   (header only if no stored model)
pb_payai_reports/tests/__init__.py
pb_payai_reports/tests/offline/…         plain unittest for catalogue, plan, periods, assemble (no database)
pb_payai_reports/tests/test_report_engine.py   tagged ('post_install','-at_install','payai_reports') — see checks
pb_payai_reports/tests/test_static.py          greps: providers contain no `.sudo(`, `.search(`, `.search_read(`, `.read_group(`, `._read_group(`,
                                               `.browse(`, `with_user(`, `env.cr`, `execute(` — only `rk_*` doors; no user-visible R1 word
```

## The plan (what the planner or the AI will hand in — validate hard)

```jsonc
{
  "version": 1,
  "kind": "report",                         // report | one_page | deck
  "title_hint": "payroll cost by department",   // words only; the engine writes real titles from templates
  "period": {"preset": "last_6_months"},     // or {"from": "2026-01-01", "to": "2026-06-30"}; presets: this_month, last_month,
                                             // last_3_months, last_6_months, last_12_months, this_quarter, last_quarter, this_year, last_year
  "filters": {"company": [1], "department": [4, 9], "country": ["VN"], "scheme": [3]},
  "items": [
    {"type": "kpi",   "measure": "payroll_gross", "compare": "previous_period"},
    {"type": "chart", "measure": "payroll_gross", "group_by": ["month"], "chart": "line"},
    {"type": "chart", "measure": "payroll_gross", "group_by": ["department"], "chart": "bar", "top": 10},
    {"type": "pivot", "measure": "payroll_gross", "rows": ["department"], "cols": ["month"]},
    {"type": "table", "measure": "headcount", "group_by": ["department", "job"]},
    {"type": "findings", "about": [0, 2]}          // rule-written sentences about earlier items (largest, change, share)
  ]
}
```

`validate_plan`: unknown measure / dimension / chart kind / preset → `PlanError` whose messages are
plain sentences and whose `suggestions` list what exists ("I can group payroll cost by department,
country, pay scheme, month …"). A dimension not offered by that measure is refused the same way.
Limits: 12 items, 2 group-bys per item, period at most 36 months, `top` 3–50. A chart kind that does
not fit the shape is replaced by the measure's default and a note is added (e.g. pie with a time
dimension → line). Text in the plan is never copied into the document (titles come from templates),
so a plan cannot smuggle a number or a sentence in.

## Measures for step 1 (each: key, label, format, model, dimensions, default chart, `is_pay`)

| Key | What | Source | Dimensions |
|---|---|---|---|
| `headcount` | active employees at the period end | hr.employee | company, department, job, country (work country), employment_type, gender (only if the field exists), scheme |
| `joiners`, `leavers` | started / left in the period | hr.employee (first contract date / departure date — use the fields the codebase already uses; find them, say which) | month, company, department |
| `payroll_gross`, `payroll_net`, `payroll_deductions`, `payroll_employer_cost` | from done/paid payslips via `pb_pay_totals()` | hr.payslip | month, company, department, country, scheme, employee (gated) |
| `payroll_total_cost` | gross + employer cost | derived | same |
| `payslip_count` | payslips in the period | hr.payslip | month, company, department, scheme |
| `average_gross` | payroll_gross ÷ payslip_count per bucket (computed in assemble, never averaged across currencies) | derived | month, company, department, country, scheme |
| `overtime_pay`, `overtime_hours` | reuse the logic of `_query_overtime_data` (payroll_data_query.py:828) | hr.payslip.line / inputs | month, company, department |
| `deduction_by_type` | reuse `_query_deduction_data` (line 868) | hr.payslip.line | deduction type, month, department |
| `contract_wage` | current contract wage (reuse `_query_salary_data`, line 705) | contracts | department, job, scheme, employee (gated) |
| `leave_days` | approved leave days in the period (only when `hr.leave` is installed) | hr.leave | leave type, month, department |
| `attendance_hours` | worked hours (only when `hr.attendance` is installed) | hr.attendance | month, department |
| `open_roles`, `applicants` | only when recruitment is installed | hr.applicant / hr.job | department, stage |

A measure whose module is missing is left out of `catalogue_for_asker()` and refused in plain
words when planned. A measure the asker's role cannot read is refused through `rk_guard` — the
engine then builds the rest of the report and adds a note ("I left out payroll cost: your role is
not allowed to see payslip totals."). If nothing is left, `build` raises `ReportAccessRefused`.

## Engine rules

1. `build(plan)`: `_rk_not_super()`; validate; `rk_filters`; for each item call the provider through
   `rk_guard`; `assemble` the document; `self.env['biz.report.kit'].validate(doc)` before returning.
   Brand: company name, logo and `primary_color` if the company has one (find the field used by the
   existing theme; else kit defaults). `meta.lang` = asker's language. `meta.as_at` = now in the
   asker's timezone. `meta.allowed_literals` = the period labels the engine itself wrote.
2. **Currency**: every pay row carries its currency (scheme's, else company's — `_sc_money`). Rows
   are grouped by currency first; with more than one currency the engine emits one figure / dataset
   / block per currency, titled with the currency name. Never a cross-currency total, average or share.
3. **Comparisons** (`compare`): previous_period or same_period_last_year → a change figure
   (percent) and a delta tone (`up_bad` for cost measures, `up_good` for headcount; from the
   catalogue). No previous data → no change figure and no fake zero.
4. **Rounding**: sums are made on full precision and rounded once at the end with the currency's
   decimal places; shares are computed from the unrounded sums; a table's total row equals the sum
   of the unrounded rows (the kit shows the rounded figure).
5. **Titles and findings** are written from translatable templates with `{{fig:id}}` tokens
   ("{dimension_label} with the highest {measure_label}: {top_label} at {{fig:f_top}}"). No digits
   in any template. Category labels (department names etc.) are data, placed in datasets and chart
   labels; when a label must appear in a sentence it is passed as a caller-side parameter — and if
   it contains a digit (a department called "Team 2") the sentence falls back to a form that does
   not name it, so the kit's digit rule still passes.
6. **Provenance**: every figure and dataset gets `source = {measure, group_by, period:{from,to},
   filters: clean, currency, rows: n}`. `drill(source)` re-validates the source like a plan item and
   returns up to 200 underlying rows (employee/payslip display fields the asker may read; for pay
   measures with rows naming people it requires `rk_may_name_people()`, otherwise returns the
   grouped rows only). Never trust ids in `source` beyond `rk_filters`.
7. **Performance** (FACTS F3): prefer `rk_read_group` for counts and sums of stored fields; payslip
   money needs `pb_pay_totals()` per payslip — batch by period bucket, prefetch `line_ids`, cap at
   20,000 payslips per build (above: refuse with "Please choose a shorter period or one company.").
8. No stored models in this phase, no controllers, no JS, no cron, no AI.

## Numbered checks

1. Offline: `python3 -m unittest discover -s pb_payai_reports/tests/offline -t .` — at least 70
   tests: every plan refusal with its suggestion list, limits, period presets on month ends /
   leap years / year boundaries, bucket labels, previous-period maths, assemble rounding rule
   (0.1 + 0.2 cases, totals equal row sums), share and change maths, currency split, top-N with
   "Other", titles and findings contain no digits and pass `biz_report_kit.kit.contract.validate`,
   labels with digits fall back.
2. Odoo tests (write them; the orchestrator runs them): for a made-up two-company world with two
   currencies and payslips built in the test — (a) each pay measure equals a direct
   `pb_pay_totals()` sum; (b) a user of company A never gets a figure, a label or a row count from
   company B, with and without a company filter naming B, through `build` and through `drill`;
   (c) a plain employee login gets the access note and no pay figure; (d) a payroll officer
   without the manager role is refused grouping pay by employee, a manager is not; (e) superuser
   `build` is refused; (f) `build` output passes the kit's `validate` and renders with
   `render_html`; (g) mixed currencies give two datasets and no cross total; (h) a measure of a
   module that is not installed is absent from `catalogue_for_asker()`.
3. `test_static.py` passes; `python3 -m py_compile` on every file; `reports/` imports with `odoo`
   blocked.
4. List in your report every place you were unsure which existing field or helper is the right
   source for a measure (joiners/leavers dates, overtime, deduction types), with file:line.

## Report back (350 words or fewer). Do not commit.
