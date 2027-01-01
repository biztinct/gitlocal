# SELFSERVE S3 — verified facts for "Payroll replay" (do not work these out again)

Read from source at the stage 1 release (`b32016229`) on 2 January 2027; code only, nothing run.
`F/` = `pb_hr_payroll_formula/`, `CS/` = `pb_client_setup/`, `FS/` = `pb_formula_studio/`,
`BP/` = `pb_blueprint/`. If a line number has moved, search for the name.

## 0. Three things that shape the stage

- A pay scheme is `hr.formula.config` plus `hr.formula.rule`. It is NOT `hr.payroll.structure`,
  which is only an optional "Legacy" link (`F/models/formula_config.py:39, 158-169`).
- `hr.formula.shadow.run` recomputes and compares without creating payslips. Its workbook
  importer (`hr.formula.shadow.import.wizard`) has no menu or button.
- Codes: underscore-free is a hard rule, non-substring is a preference
  (`docs/FORMULA_ENGINE_CONVENTIONS.md:112-132`); country starter templates still enforce
  non-substring (`F/models/formula_config_template.py:167-207`).

## A. Start pack: past pay months (as released in stage 1)

| Item | Fact |
|---|---|
| Files | xlsx, xls, csv, pdf; up to 6 current files (`CS/models/start_pack.py:210-215`) |
| Size | 10 MB (`CS/models/start_files.py:56`; `start_pack.py:200`); request cap 11 MB (`CS/controllers/start_pack.py:68`) |
| Stored | `pb.cs.upload`, kind `pay`, state `kept`, shown as "Saved" (`start_pack.py:38-67, 216`); private attachment (230-231) |
| Read | Nothing. Only name, size and type are checked; text indexing is off (19-31, 229) |
| Template | None ("Choose the people or calendar template.", 164) |
| Remove | `remove_pay` sets state `removed`, `current=False` (294-296) |

Client screen: "We will use these to build and check your pay set-up." / "Keep up to six Excel,
CSV or PDF files. We store them here without reading them." (`CS/views/start_pack.xml:180-181`).
Administrator: a "Start pack" card in the review with a file link and status
(`CS/static/src/review.xml:21-33`; rows from `start_pack.py:395-413`). No period or month field on
the upload. On a live site the start pack closes (`start_pack.py:115-116`).

Handbook: stored as `pb.cs.source`, kind `files`, `start_pack=True` (`start_pack.py:97-100,
202-205`); uploading does not read it; it joins the shared library that "Read everything" can
later send to the AI (`CS/models/reading.py:186-190, 305-306`).

## B. Workbook import with formulas

Main importer: `hr.formula.multisheet.import.wizard`
(`F/wizards/multisheet_import_wizard.py:29-54`); steps upload, sheets, columns, order, review,
missing fields, confirm. Doors: `action_import_from_excel_multisheet` ("Set Up Columns from
Excel", `formula_config.py:1662`); Formula Studio `cfg_import_excel`
(`FS/models/pb_formula_studio.py:13884`); guided set-up `openExcel`
(`BP/static/src/js/blueprint.js:1218`, returns to the journey,
`BP/models/formula_config_ext.py:25-46`). An older `hr.formula.import.wizard` also exists
(`F/wizards/formula_import_wizard.py:18`).

Layout:
- Colour mode is the default (`use_color_coded_excel_import`, `formula_config.py:378-382`):
  yellow/amber rows = heading block, the row above = payslip identifiers, the green row =
  formulas (`multisheet_import_wizard.py:2111-2159`). With no yellow/amber rows it stops: "Could
  not detect header rows from color-coded Excel file." (2129-2130).
- Colour mode off: heuristic header search over 30 rows, skipping merged category rows
  (`F/formula_engine/header_detector.py:50-63`); a defined name `PayrollHeader` overrides it
  (457-472).
- The first formula found in the first 5 data rows defines the whole column (1750-1790).
- Joining sheets needs a primary key column (130-135). Optional `Tax Map` sheet with a fixed
  header (`F/formula_engine/tax_workbook.py:12-33`). `.xls` is accepted by name (387) but opened
  with openpyxl (408).

Functions (the one table, `F/formula_engine/functions.py:62-151`): SUM, AVERAGE, MIN, MAX, ABS,
ROUND, ROUNDUP, ROUNDDOWN, CEILING, FLOOR, INT, MOD, SIGN, POWER, SQRT, COUNTA, SUBTOTAL, ROW, IF,
IFERROR, ISBLANK, AND, OR, NOT, TRUE, FALSE, SUMIF, SUMIFS, VLOOKUP, BRACKET (the product's own),
DATE, YEAR, MONTH, DAY, DAYS, DATEDIF, EDATE, EOMONTH.

| Case | Behaviour |
|---|---|
| TODAY, NOW | Refused with their own message (`functions.py:175-178`) |
| Any other name (INDEX, MATCH, HLOOKUP, XLOOKUP, IFS, LEFT…) | Refused at the check (`functions.py:281-316`; `F/models/formula_rule.py:2051`) |
| `&` joining text | Raises (`formula_rule.py:1129-1133`) |
| VLOOKUP | Replaced by a column reference; the lookup key is dropped (`formula_rule.py:1148-1169`; cross-sheet `multisheet_import_wizard.py:1431-1458`) |
| SUMIF | One person's row only, not a real range sum (`formula_rule.py:2671-2703`) |
| Unresolved reference | Becomes `#REF!`, never 0 |
| Named ranges in formulas | No support found |
| Formula that fails when run | Returns 0.0 (`formula_rule.py:2558-2586`) |

The review step warns on lookups matched by position and same-column references at different rows
(`F/wizards/multisheet_import_preview.py:626-642`). Output: creates or updates `hr.formula.rule`
on an EXISTING config, typed input / constant / formula (`multisheet_import_wizard.py:3016-3103`);
no structure, people or payslips; non-numeric constants import as 0 with a sticky warning
(3074-3086, 3134-3141); the scheme's state is not changed. Tests: `BP/tests/test_workbook.py:75-158`,
`F/tests/test_country_tax_mapping.py:64-162`; standalone `F/tools/import_resolution_battery.py`,
`excel_semantics_battery.py`.

## C. Creating a pay scheme

- States: draft, testing, validated, active, archived (`formula_config.py:529-535`).
- Guided wizard `pb.formula.blueprint`, steps start, rules, connect, outputs, test, finish
  (`BP/models/blueprint.py:23, 51`). `bp_start(vals, token)` creates a draft config; repeat
  presses return the same draft (`BP/models/blueprint_studio.py:354-447`); `template_key='excel'`
  starts empty (386-389). `bp_finish` "Never activates anything for real pay"
  (`BP/models/blueprint_finish.py:664-696`).
- Going live: `action_activate` needs an approved proposal when a "Scheme change" route is
  published; otherwise one press, recorded (`F/models/scheme_gate.py:10-20, 192-195`).
- Pay Builder (`pb.pay.builder`) works out pay for one person or offer; it does not build schemes.
- The person's scheme: `pb.person.scheme` (`employee_id`, `config_id`, `date_from`, `date_to`,
  `pb_scheme_map/models/pb_person_scheme.py:46-73`); resolved answer `hr.employee.pb_paid_by_id`
  (`pb_scheme_map/models/hr_employee.py:49`).
- Country starters (`hr.formula.config.template`, copied by `seed_config`,
  `formula_config_template.py:213`): `vn_standard_2026` (pb_pack_vn), `vn_complete_2026`
  (BP/data), `id_`, `in_`, `my_`, `sg_`, `th_standard_2026` (pb_pack_*), `in_ctc_fbp`
  (`pb_new_hire/data/india_ctc_template.xml:4`). Cambodia: none.

Pay inputs:

| What | Where |
|---|---|
| Basic wage, allowances | `contract.wage`, `contract.advantages_ids` (`pb_pay_builder/models/builder.py:67-68`) |
| Monthly template inputs | `pb.payroll.month.inputs`, unique per person, scheme, period (`pb_payroll_templates/models/templates.py:68-79`); `download`, `review`, `confirm` (564, 790, 946) |
| Pay data file | `hr.payroll.import.batch` / `.line` (`F/models/payroll_import_batch.py:92`); `action_load_file` 720, `action_validate` 1520, `action_process` 1549 (**creates** employees, contracts, payslips) |
| Approved one-off inputs | `hr.payroll.period.input` (`F/models/payroll_period_input.py:35`) |
| Connected-system feed | `hr.api.data.store` (`F/models/api_data_store.py:43`) |

## D. Comparing with past pay

`hr.formula.shadow.run` (`F/models/shadow_run.py:39`) with child models period, line (one person
in one period), discrepancy, cluster (420-507).

- Screen "Shadow Parallel Run" under the formula root menu (`FS/views/pb_shadow_run_action.xml:9-13`).
  From the screen it starts only from the site's own payslips (`create_from_payslips`,
  `shadow_run.py:86`; `FS/static/src/js/shadow/shadow_run.js:57`).
- From a client workbook: `hr.formula.shadow.import.wizard` (`F/wizards/shadow_import_wizard.py:26`);
  its action (`shadow_import_wizard_views.xml:44`) is referenced nowhere else. Needs an existing
  scheme (30). One sheet and one period per import; the period is a text label, no dates
  (132-134). Headings matched to components by exact normalised code or name (74-97). People
  matched by badge, ID number or record id — NOT staff number (167-177); unmatched people are
  still kept as lines (144-155). Input and constant columns feed the calculation; only formula
  columns are compared (119-127).
- Compute: `prepare_shadow`, `compute_shadow_batch`, `finalize_shadow` (237-305); "NEVER creates
  hr.payslip" (251); no check that the scheme is active.
- Compares each component per person. No Gross / Deductions / Net comparison.
- Tolerance, absolute per component: currency 1.0, percentage 0.0001, integer 0, other 0.5
  (`F/formula_engine/comparison.py:73-82`); editable as JSON.
- Clusters by component, period, sign and size (`shadow_run.py:367-373`); each has a cause label,
  a resolution (pending, fixed, accepted, wontfix) and a note (501-507). No suggested-fix field.
  The cluster table shows counts and average difference, no per-person list
  (`FS/static/src/xml/shadow_run.xml:154-173`).
- Sign-off: the "Certificate" button writes `certified` with no match condition
  (`shadow_run.js:155-161`).
- A failing rule evaluates to 0, so it shows only when the expected value differs beyond
  tolerance (`F/models/formula_simulation.py:77-83`).
- Tests for the shadow run: none found.

Other comparison features: `hr.formula.simulation` (scheme change against a past run,
`formula_simulation.py:108`); `hr.formula.period.comparison` (two pay runs,
`F/models/formula_period_comparison.py:62`); `hr.formula.sample.data` (sample tests with expected
values, `F/models/formula_sample_data.py:91-170`); `pb.cs.past` (client set-up "past examples";
for payroll, month and pay date only, `CS/models/past.py:22, 45`).

## E. Computing a past month

- Real path: `prepare_run` then `compute_batch` (`pb_payrun_wizard/models/pb_payrun_wizard.py:1635,
  1746`) create a real draft run and payslips; needs a running contract covering the period
  (1778-1782, 1858-1883) and an ACTIVE scheme (`F/models/hr_payslip_formula.py:183-188`).
- Paths that write no payslip: `_evaluate_config_overlay(config, inputs)` — a dictionary in and
  out, no writes (`formula_simulation.py:41-105`); `preview_from_payslip` (needs a payslip,
  `pb_formula_studio.py:2302-2330`); the take-home calculator (`FS/models/take_home.py:8-16`).
- Live marker: `pb_settings.live`, per page `pb_settings.live.<page>` e.g. `.pay`
  (`pb_settings/models/setup_progress.py:50, 355-368`). Client set-up checks only the main key.

## F. Totals

`pb_pay_totals()` on payslip lines returns gross, deductions, net, employer_cost
(`om_hr_payroll/models/pay_bands.py:91-117`): band from `pay_role`, falling back to the category
code (57-69); gross = the scheme's own gross line, or BASIC + ALW (112-113); deductions summed as
absolute values (106-107); detail lines skipped (71-89). It needs payslip lines;
`FS/models/take_home.py:130-151` runs it on unsaved ones.

## G. AI in pay today

| Call | What is sent |
|---|---|
| Import "AI review" (`multisheet_import_preview.py:453-469`) | Flagged codes, sheet and column names, reasons (can include formula text and a sample value, 399-430) |
| Shadow "Name causes with AI" (`shadow_run.py:377-403`) | Component codes, periods, counts, average differences |
| Studio sample generator (`pb_formula_studio.py:14640-14687`) | Input codes, names, observed min and max |

These use the studio's own key `pb_formula_studio.llm_api_key` and call the service directly,
without the redaction helper (`pb_formula_studio.py:45, 14952-14975`). Client set-up guard:
`local_pay_answer` keeps every PY- question, AT-06, NS-12, NS-20, OP-16…OP-23 out of prompts
(`CS/models/reading.py:51-54, 193-211`); pay uploads are in `pb.cs.upload`, which the reading
inventory does not include (186-213). Daily cap `pb_client_setup.daily_reads`, default 20, per
plan per day (180-184). AI settings homes: `payroll.ai.config` per company with a `client_setup`
purpose (`reading.py:81-85`); company fields `payai_tier_*` (`CS/models/setup_packs.py:292-298`).
No "what PayAI may read in pay files" setting exists.

## H. Pay questions in the bank

Band `files`, source `pay` (12): AT-06 working days per month; PY-01 groups needing a different
pay scheme; PY-06 what makes up a person's pay; PY-07 allowances and what earns each; PY-08
deductions and their order; PY-10 pay for part of a month; PY-13 which pay values come from a
file, staff records or another system; PY-28 components shown in workbooks and input screens;
NS-12 pay items from a spreadsheet; OP-20 a mapped amount from several source rows; OP-21 trial
payslips used to confirm a scheme; OP-24 evidence used for checks (topic `area_plat`). None is
filled from a file today; a `files` question outside `START_KEYS` shows under "Your answers"
(`CS/models/plan.py:61-65`).

Guided packs that apply pay settings: `payday`, `pay_closing_day`, `pay_change_alert`,
`other_name_account`, `tax_year_start`, `normal_days`, `pay_month_dates`.
