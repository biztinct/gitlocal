# DOCSTUDIO phase R — Report builder: build your own report from any data (study line 900)

You are implementer AND tester/self-reviewer. Read `DOCSTUDIO_LEDGER.md` first, then
`DOCSTUDIO_REPORTS_FACTS.md` (verified plumbing — do not re-derive). Structural precedent
for this kind of work: `docs/handovers/wdgap/WDGAP_QF2_HANDOVER.md` + `WDGAP_QF2_FACTS.md`.
Branch `docstudio-r` from `origin/19.1`. New module: **`pb_report_builder`**. No deploy.

## 1. Scope

Today the Explorer covers payroll only and the other areas have fixed measures (FACTS §1,
§5, gotcha 1). Build a screen where anyone with access can make their own report from
people, contracts, leave, attendance, hiring, assets, training, expenses and goals —
together — save it, share it and take it to Excel.

- **R1 Home tab.** A "Build a report" tab in the Insights hub via
  `registry.category("pb_insights_hub_lens")` (FACTS §5; sequence ≥ 20; `pb_insights_hub`
  must stay Python-free with its fixed lens order — add by registry only; template to copy:
  `pb_people_reports/static/src/js/people_reports.js:204-224`, lens + ⌘K row + `probe`).
  Start view = "My reports" (mine + shared with me, cards with subject, columns count,
  last opened) and "Start from an example" (R7).
- **R2 Subjects ("What is each row?").** A server registry of subjects, each: plain label,
  base model, who may open it, the link to the employee, the date used for the period
  filter, and a curated field list with plain labels. Ship these, each only when its model
  exists (probe pattern, no hard dependency beyond `hr`):
  People (`hr.employee`), Contracts (`hr.contract`), Time off requests (`hr.leave`),
  Attendance (`hr.attendance`), Open roles (`pb.hiring.requisition`), Applicants
  (`hr.applicant`), Assets (find the asset model used by `pb_assets/models/pb_assets_board.py`),
  Training (`pb.training.assignment`), Expense claims (`pb.expense.claim`), Goals
  (`pb.goal.set`). Use the model/field names in `pb_insights/models/module_insights.py:62-173`
  (`MEASURES`) as the verified starting list of what exists.
- **R3 Fields from anywhere.** For any subject that links to an employee, the field list
  also offers "About the person" (the People fields: department, job, manager, company,
  country of work, location, contract type, start date, own fields…). For the People
  subject, offer "Counts from other areas" columns computed per person for the chosen
  period: time off days taken, days attended, assets held, training completed, open
  expense claims, goals set. That is how one report mixes leave, attendance, hiring and
  assets.
- **R4 Build by clicking (HERO MOMENT).** Left: field list (search, grouped). Centre: a
  live table that fills with real rows the moment a field is clicked (first 50 rows,
  skeleton shimmer while loading, row count "1,204 rows" above). Column header menu: sort,
  filter, total (sum/average/count for numbers, count for the rest), "Group by this",
  hide; drag to reorder. Filter bar with chips (field, is / is not / contains / is one of /
  is empty / between for dates and numbers) and a period picker (this month, last month,
  this quarter, this year, last 12 months, custom) bound to the subject's date.
- **R5 Group and total.** Group by up to two fields → collapsible groups with subtotals
  and a grand total; a "Summary only" switch shows one row per group. Totals never add two
  currencies: a money column is totalled per currency (standing rule).
- **R6 Save, share, Excel.** Name + Save; "Share with everyone who can open reports";
  duplicate; delete; Excel download of the full result (cap 10,000 rows, said plainly when
  hit). Model `pb.report.definition` — clone `pb.explorer.view` and its rules
  (`pb_explorer/models/pb_explorer_view.py:42`, `security/pb_explorer_rules.xml`): `name`,
  `user_id`, `shared`, `subject`, `spec` Json, `sequence`; caps 80 chars / 50 per owner.
- **R7 Examples.** 8–10 ready recipes created on demand from code (not data records):
  e.g. "Time off taken by department this year", "People by country and contract type",
  "Assets held by person", "Applicants by open role and stage", "Training still to
  complete", "Joiners and leavers this quarter", "Contracts ending in 60 days". An example
  whose subject the user cannot open is not shown.
- **R8 Contract C1/C2.** Implement `_pbxl_table()` on `pb.report.definition` (ledger C1)
  and render the registry button from C2 in your toolbar when present.

## 2. Binding non-goals

- Charts, scheduled email, PDF output, Excel layouts: not in this phase (B/X/wave 2).
- Payroll figures: the Explorer stays the home for pay analysis. Do NOT add payslip lines
  or `pb.fact.*` as a subject. The only pay field offered is contract pay on the Contracts
  subject, behind the pay gate (rail R2). Do not touch `pb_explorer/` (phase X edits it).
- No free-form formulas, no SQL, no joins the user types. Curated subjects only.
- Do not edit `pb_insights_hub`, `pb_insights`, `pb_form_studio*`, `biz_access`.

## 3. Architecture — exact seams

- Facade `pb.report.builder` (AbstractModel, inherits `pb.group.scoped` —
  `pb_group/models/pb_group_visibility.py:440` — for company/division/department narrowing;
  apply `_visible_companies` to every subject that has `company_id`). `_GATE_GROUPS` +
  `_require()` on every RPC (cockpit pattern, FACTS §6: clone `pb_workforce_insights` for
  the skeleton and `pb_people_reports` for a hub tab with Excel).
- Subject registry: method `_pbrb_subjects()` returning a dict; each entry
  `{key, label(), model, employee_path, date_field, groups, fields: [{key, path, label(), type, pay?, agg?}], counts?}`.
  Labels are built in functions (literals in module-level dicts are never translated —
  FACTS §1 "Translated words are built in functions"). Other modules extend by overriding
  `_pbrb_subjects`.
- **Read as the user, through the ORM, never sudo** (FACTS §5; ledger DS-3):
  - a subject is offered only if `env[model].has_access('read')`;
  - a field is offered only if the model's `_has_field_access(field, 'read')` says yes
    (this is what Access Studio overrides — `studio_policy.py:294`); `pay: True` fields
    additionally need the pay groups (reuse the test in `pb_contracts/models/pb_contract_360.py:261`
    `_cd_unmask_wage`);
  - rows via `search_read`/`_read_group` with the user's record rules;
  - "About the person" fields are read through the employee link as the user; if the user
    cannot read `hr.employee` records, those fields are not offered;
  - "Counts from other areas" use `_read_group` on the other model grouped by its employee
    field, as the user; no access = column not offered.
- `_clean_spec(spec)`: every key in a spec must match the registry for the CURRENT reader
  (clone the idea of `pb.explorer._clean_spec`, `pb_explorer.py:555`). Opening a shared
  report that contains a column the reader may not see drops that column and returns a
  note ("2 columns are hidden because you may not see them"); it never errors and never
  leaks the values. Filters on a dropped field are dropped too, with the note saying the
  result may be wider.
- RPCs: `schema()`, `my_reports()`, `run(spec, offset, limit)` → `{columns, rows, total,
  groups, notes}`, `save / update / remove / duplicate`, `open(id)`, `examples()`,
  `export_xlsx(spec)` → `{file_b64, filename, rows, truncated}` (openpyxl; write text with
  the formula-safe writer — clone `_set_text` from
  `pb_filter_kit/models/filter_mixin.py:744` — FACTS gotcha 6; file name via
  `product_label(env)`).
- Own fields: probe `'pb.form.studio' in env` → `fields_for(model, 'list')`
  (`form_studio.py:1756`) as the real reader; standard-field renames via
  `_pbfs_std_label_of` (`form_standard.py:541`) so the report uses the customer's words.
- Paths: only dotted paths declared in the registry (`employee_id.department_id`), display
  value by type (many2one → display name; selection → its label in the reader's language;
  dates → date; money → number + currency). Sorting/grouping on stored fields only; mark
  non-stored fields `sortable: False`.
- Performance: screen page = 50, "Load more"; grouped mode uses `_read_group`; cap
  `EXPORT_CAP = 10000`; counts columns computed in one `_read_group` per count, not per
  row. Target: 2,000 people × 12 columns < 1.5 s locally.

## 4. Safety rails

- R1 No sudo, no raw SQL anywhere in this module. A test greps the module for `sudo(` and
  `cr.execute` and fails if found (allow-list nothing).
- R2 Pay: contract pay is visible only to the pay groups, in the table, the Excel file,
  filters, sorts and totals (a filter on pay must not leak ordering to others).
- R3 A shared report never shows a reader more than they could see on the normal screens:
  test with three users (administrator, HR user, a manager with department scope).
- R4 Spec is validated on every call; unknown keys are refused; no domain or field name
  from the client reaches the ORM unvalidated.
- R5 Excel: formula-injection safe; file contains only what the reader may see.
- R6 Silent install: no records created, no cron, no mail.
- R7 Never add two currencies.
- R8 White-label, plain words, vi + id.

## 5. Design (binding)

"extreme WOW, intuitive, out-of-this-world experience, best in class." Benchmark:
Airtable/Notion-table feel, not a wizard. Hero = R4: click a field, the column slides in
with real data. Empty state teaches in one line ("Pick what each row is, then click the
fields you want"). Every failure says why and what to do ("You cannot see Applicants. Ask
your administrator for Hiring access."). Keyboard: `/` focuses field search, Enter adds,
⌘S saves, ⌘Z undoes the last change to the layout (keep a small undo stack). Quiet board,
Lucide icons, no emoji, locked palette. Use the filter kit components where they fit
(`pb_filter_kit`: `PbListTable`, `saveFile` — FACTS §6). Test INSIDE the Insights hub at
1280 and 1440, and in Vietnamese.

## 6. Numbered test cases

1. Install on the live module set: clean, nothing created.
2. Each shipped subject: schema lists it only when its model exists and the user may read it.
3. People + 6 fields + own field: rows match a direct ORM read as that user.
4. Time off subject + "About the person: Department" + period this year + group by
   department with total days: totals equal an independent `_read_group`.
5. People + "Counts from other areas" (time off days, assets held) for a period: equal to
   independent counts for five sampled people.
6. Filters: each operator × type (table-driven).
7. R1 grep gate. R4 fuzz: unknown subject/field/operator and a hostile domain are refused.
8. R2/R3: three users open the same shared report with a pay column and a hiring subject:
   administrator sees all; HR user without pay sees the pay column dropped + note; scoped
   manager sees only their department's rows. Excel for each matches the screen.
9. Access Studio: mark `hr.employee.identification_id` masked for a role → field vanishes
   from that role's list and from a shared report, no traceback (ledger DS-3).
10. Money: two currencies in one column → per-currency totals, never one sum.
11. Save, reopen, duplicate, share, delete; caps enforced with a plain message.
12. Excel: 12,000-row result → 10,000 rows + plain note; a value starting with `=` is text.
13. C1: `_pbxl_table()` shape exactly as the ledger says (types, python values).
14. C2: toolbar shows the Excel-layout button when a fake component is registered, nothing
    when absent.
15. Performance target in §3 measured and reported.
16. Existing suites for `pb_insights_hub`, `pb_insights`, `pb_people_reports` — failure set
    equals baseline (`test_the_lens_order_matches_the_mockup` must still pass).
17. Browser walk (Chrome MCP, console clean) inside the hub: example → edit → group →
    filter → save → share → Excel; as HR user too.
18. PO parse gate; static gates.

## 7. Report back — `DOCSTUDIO_R_REPORT.md`

Per item R1–R8; the final subject/field registry as a table (so the owner can read what
each report can contain); test table; rails evidence; C1/C2 notes; deploy notes; design
self-score; owner questions as plain questions; left for later; gotchas → ledger rows.
Final message under 250 words.
