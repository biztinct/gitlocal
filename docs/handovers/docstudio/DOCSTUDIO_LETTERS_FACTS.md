# DOCSTUDIO — verified plumbing: letters, payslip PDF, printables, contract drawer (recon 2026-11-22)

Do not re-derive; re-locate by name if a line moved.

I found answers for all six areas. One finding matters most for the design: the letter template screen exists but nothing in the app opens it (gotcha 1).

## 1. Letter engine (`pb_lifecycle`)

**Models**: `/Users/adity/Documents/GitHub/gitlocal/pb_lifecycle/models/letter.py`
- `PLACEHOLDERS` :37-45: `employee_name, job_title, department, company, date, joining_date, extra`. `PLACEHOLDER_HELP` :47.
- `LETTER_TYPES` is in `pb_lifecycle/models/lifecycle_common.py:71-86`: `experience, probation_pass, probation_extend, probation_fail, incentive, ff_cover, pip, pay_review, pay_change, custom`.
- Other modules add types through `selection_add` on the template only:
  - `offer`: `pb_hiring/models/offer.py:63-67` (`OFFER_LETTER_TYPE`, `hiring_common.py:516`)
  - `employment_cert`, `salary_cert`: `pb_me_letters/models/letter_template.py:17-22`
  - `promotion`, `transfer`, `job_change`: `pb_job_change/models/job_change_inherits.py:20-39`
  - `pay_scale_raise`: `pb_pay_scales/models/scale_raise.py:90,1387-1392`
  - Do not add `selection_add` to `pb.hr.letter.letter_type`. It is a related field, and doing so breaks the registry load (`offer.py:70-80`).
- **`pb.letter.template`** :56-81 has these fields:
  - `name` (translate), `sequence`, `letter_type`, `subject` (translate)
  - `body_html` = `fields.Html(translate=True, sanitize=True)` :68
  - `vault_category_id` → `pb.employee.document.category`, `active`, `company_id` (empty means shared)
  - method `placeholder_help()`
- **`pb.hr.letter`** :84-119 (inherits `mail.thread`) has these fields:
  - `employee_id` (required), `template_id` (required), `letter_type` (related, stored), `case_id` → `pb.journey.case`, `subject`
  - `rendered_html` (`Html`, `sanitize=False`), `state` draft/generated/sent
  - `attachment_id`, `document_id` → `pb.employee.document`
  - `context_json` (extra placeholders as JSON), `generated_at`, `generated_by`, `company_id`

**Body format**: HTML with `${name}` placeholders. They are filled by `string.Template.safe_substitute`, never evaluated (`action_generate` :178). It is not QWeb and not `{x}`.
- `_placeholder_values()` :133-160 HTML-escapes every value. Keys in `context_json` override or add placeholders (:158).
- `_joining_date()` :162-169 uses `first_contract_date`, otherwise the earliest `contract_ids.date_start`.
- `date` and `joining_date` come out as ISO strings via `fields.Date.to_string` (:144-145).
- Two narrow exceptions skip escaping:
  - `pb_pip/models/letter_ext.py`: type `pip`, key `objectives`
  - `pb_comp_ben/models/letter_ext.py:42-49`: type `incentive`, key `extra`

**Flow**:
- `action_generate()` :171 → `_make_pdf()` :193 → `_file_in_vault()` :220
- `_make_pdf` uses `env.ref('pb_lifecycle.action_report_hr_letter').sudo()._render_qweb_pdf('pb_lifecycle.report_hr_letter_document')`. That is QWeb rendered by wkhtmltopdf. It creates an `ir.attachment` on `pb.hr.letter` and unlinks the old one.
- `_file_in_vault` (sudo) copies the attachment into a new `pb.employee.document` with `employee_id`, `category_id`, `name`, `attachment_id`, `issue_date`, `company_id`. If no category is set it falls back to `pb_employee_vault.cat_other`. It returns early if `document_id` is already set.
- `action_send()` :257 → `_action_send_now()` :310 uses mail template `pb_lifecycle.mail_template_letter_delivery`, with `email_to` passed explicitly.
- `action_open_pdf()` :347 returns `/web/content/<att>?download=true`.

**Report**: `/Users/adity/Documents/GitHub/gitlocal/pb_lifecycle/report/hr_letter_report.xml`
- Report action `action_report_hr_letter` :8-17 (model `pb.hr.letter`, `qweb-pdf`, bound to the Print menu).
- Template `report_hr_letter_document` :23-51 calls `web.external_layout` (company logo, header and footer). It prints the date, the subject `<h3>`, `t-out="o.rendered_html"`, and a hard-coded "Authorised signatory" block with the company name.
- It uses the default paper format.

**Approval** (`pb_lifecycle/models/letter_approval.py`):
- `pb.hr.letter` also inherits `biz.approval.adapter.mixin`, with process key `letters` (:34).
- `PAY_LETTER_TYPES` :40. Hooks: `_approval_validate` :64, `_approval_context` :74 (its revision covers `rendered_html`), `_approval_capabilities` :111, `_approval_apply` :149 (re-calls `action_send` with context key `LETTER_WRITE='pb_letter_approved_send'`, `letter.py:33`).
- `_approval_seed_default` (HR lead route), a seat→read rule (`BizApprovalRequestSeatLetter`), and a company-create seed.
- Process data is in `pb_approval_config/data/processes_p7.xml:18`.
- Generating a letter is not gated. Only sending goes through approval.

**Languages**: the engine itself has no language handling. The body is read in the current env language, because `body_html` is `translate=True`, so translations are stored per term.
- Only `pb_me_letters` sets a language: `certificate.py:41` `LANGS=('en_US','vi_VN','id_ID')`; :191 and :243-253 use `with_context(lang=rec.lang)`.
- Only `pb_me_letters/i18n/{vi_VN,id_ID}.po` contains `model_terms:pb.letter.template,body_html` entries (5 each). No other module's .po file translates a template body.

**Where HR edits templates today**: a plain form view only.
- `pb_lifecycle/views/letter_views.xml`: `view_letter_template_form` :21-60 uses `<field name="body_html" widget="html"/>` with a static placeholder hint :42-54. Also `action_letter_template` :62, `view_hr_letter_form` :96 (Prepare / Email it / Open the PDF buttons), and `action_hr_letter` :144.
- The OWL entry points open only the letters list (`action_hr_letter`): `pb_lifecycle/static/src/js/journeys.js:538-540` and `lifecycle_palette.js:95-103`.

**Access** (`pb_lifecycle/security/ir.model.access.csv:17-30`):
- Template: user read-only, admin full access.
- Letter: user read, manager read/write/create, and `base.group_user` read for approval seats.
- Company rules `rule_letter_template_company` and `rule_hr_letter_company` are in `pb_lifecycle_security.xml:102-112`.

**Shipped templates** (all `noupdate="1"`, company-less):
- `pb_lifecycle/data/letter_template_data.xml`: `letter_template_experience` :11, `letter_template_probation_pass` :39, `letter_template_incentive` :64
- `pb_probation/data/letter_template_data.xml`: `letter_template_probation_extend` :26, `letter_template_probation_fail` :61
- `pb_contract_lifecycle/data/letter_template_data.xml`: `letter_template_extension` :27, `letter_template_permanent` :61 (both type `custom`)
- `pb_offboarding/data/letter_template_data.xml:14` `letter_template_ff_cover`
- `pb_pip/data/letter_template_data.xml:31` `letter_template_pip`
- `pb_me_letters/data/letter_template_data.xml`: `letter_template_employment_cert` :14, `letter_template_salary_cert` :31
- `pb_hiring/data/letter_template_offer.xml`: `letter_template_offer_generic` :28, `letter_template_offer_vietnam` :68

**Callers**:

| Area | Module / entry method | Template / type | Extra keys |
|---|---|---|---|
| Probation verdict | `pb_probation/models/probation_review.py:991 _prepare_letter(verdict)`, called from `_verdict_pass/extend/fail` :862/896/932; `VERDICT_LETTER` :53-55 | probation_pass / _extend / _fail (by xmlid) | `strengths`, `new_trial_end`, `improvements`, `trial_end` |
| Contract extend / make permanent | `pb_contract_lifecycle/models/contract_review.py:489 _tell_them` → `:793 _prepare_letter(xmlid)` | `letter_template_extension` / `_permanent` (custom) | `new_start`, `new_end`, `extra` |
| Offer (Hiring) | `pb_hiring/models/offer.py:430 action_prepare_letter` (on approval, `_on_approved` :528). **Does not create `pb.hr.letter`**: it renders on `pb.hiring.offer.rendered_html` with its own `_placeholder_values` :386 and `${lines}` table :410, and its own report | `offer`; picked by `_pick_template` :337 (company + country name in the template name), or by `pb.hiring.cost.profile.letter_template_id` (`offer_cost.py:28,55-67`) | `candidate_name, job_title, department, company, location, start_date, monthly_total, annual_total, currency, manager, date, lines` |
| Job change | `pb_job_change/models/job_change.py:1243 _make_letter` (called :1151); `_letter_template` :1204 creates the template at runtime if missing | promotion / transfer / job_change | `effective_date`, `changes`, `pay_line`, `reason` |
| Pay review / change | `pb_pay/models/pb_pay_apply.py:337 _make_letters(source, limit)` (called :243, `pb_pay_change.py:447`, cron `_cron_letters` :392); `_letter_template` :420, `_build_template` :440 | `pay_review` / `pay_change` (:56-57) | `old_pay`, `new_pay`, `increase_pct`, `effective_date`, `reason` |
| Pay scale rise | `pb_pay_scales/models/scale_raise.py:1309 _make_letters` override → `_pbs_raise_letters` :1319; `_pbs_raise_template` :1362 | `pay_scale_raise` | + `scale`, `grade`, `step` |
| Award (incentive) | `pb_comp_ben/models/incentive.py:157 _make_letter` / `action_make_letter` :151; template search :146 | `incentive` (`comp_common.py:126`) | `extra` (raw markup) |
| PIP | `pb_pip/models/pip_case.py:~1083 _prepare_letter` (`LETTER_PIP`, `pip_common.py:84`) | `pip` | `plan_start`, `plan_end`, `objectives` (raw), `checkin_freq`, `hr_owner` |
| Offboarding | `pb_offboarding/models/offboarding_automation.py:91 _auto_experience_letter`, :123 `_auto_ff_cover`, `_letter_for` :63 (journey task automation handlers :52-60) | experience / ff_cover (the step's `letter_template_id` wins) | `last_working_day`, `settlement_date`, `net_payable`, etc. |
| Workflow studio "Create something" | `pb_lifecycle/models/workflow_steps.py:47-52` creator, :303-314 creates a draft `pb.hr.letter` (not generated) | any | none |
| Certificates (`/my/certificates`) | `pb_me_letters/models/certificate.py:239 _pb_issue` (from `_after_approval_transition` :278); `_pb_template` :214 (company's own template, then shipped xmlid); `_pb_values` :189. Routes in `pb_me_letters/controllers/portal.py`: list :56, ask :64, pdf :80 | employment_cert / salary_cert | `certificate_no`, `purpose`, `salary`, `date`, `joining_date` (formatted) |

Client actions that open a letter PDF: `pb_contract_lifecycle/models/pb_contractlife.py:887 open_letter_action`, `pb_probation/models/pb_probation.py:737`, `pb_pip/models/pb_pip.py:839`, `pb_job_change/models/job_change_board.py:650`.

**Letter-like outputs that deliberately avoid the engine**:
- `pb_conduct`: its own models `pb.conduct.letter.template` (`conduct_setup.py:60-78`, **`body` is a `Text` field** with `${...}` placeholders, translate=True) and `pb.conduct.letter` (`conduct_letter.py:38`). It has its own language choice `_letter_lang` :88 and its own report.
- `pb_review_forms/models/review_entry.py:346-358` renders its own PDF and files it in the vault.

## 2. Payslip themed PDF and the "layout from a photo" feature

Module `pb_hr_payroll_formula` holds the data; the UI is in `pb_formula_studio`.

**Fields on `hr.formula.config`** (`pb_hr_payroll_formula/models/formula_config.py`):
- Theme fields :633-662: `theme_accent` (fixed palette selection), `theme_font`, `theme_logo` (Binary, falls back to the company logo), `theme_show_logo`, `payslip_header_html`, `payslip_footer_html`, `payslip_layout_html` (all Html, sanitize=True).
- Token regex `{{pb_component:<rule_id>:label|value|both}}` ~:695 and `{{pb_meta:<key>}}` with `PAYSLIP_META_KEYS` :703-717.
- `_payslip_token_value` :759.

**Sections and line order**:
- `hr.payslip.config` (`models/payslip_config.py:6-50`): `salary_structure_id` (points at `hr.formula.config`), `identifier`, `label`, `label_vi`, `color_key`, `collapse_when_empty`, `note_html`, `sequence`.
- On `hr.formula.rule` (`formula_rule.py`): `appears_on_payslip` :649, `payslip_sequence` :656, `visibility_rule` (always / when_nonzero / never) :661, `payslip_identifier` :114.

**Photo / PDF import ("visual document")**:
- `hr.formula.config.payslip_document` is a JSON field (`models/payslip_document_models.py:14`). It holds JPEG page images plus positioned fields in PDF points.
- Validator, renderer and ReportLab PDF code: `models/payslip_document.py` (`validate_document` :40, `render_pages` :164, `render_html` :176, `register_fonts` :197 for the DejaVu fonts, `render_pdf` :239).

**Rendering**:
- Report `pb_hr_payroll_formula.action_report_payslip_themed` (`report/payslip_themed.xml:27-36`) on model `hr.payslip`. Paper format `paperformat_payslip_themed` :14. Template `payslip_themed` :38 uses `web.basic_layout`, not `external_layout`. It has a `layout_html` branch and a sectioned branch with `header_html`, `footer_html` and the net card.
- Data comes from `hr.payslip._themed_payslip_render()` (`models/hr_payslip_formula.py:1390`). Language: `label_vi` is used when the context language is Vietnamese. It is also overridden in `pb_expense_payroll/models/hr_payslip.py:375` and `pb_retro/models/retro_backpay.py:1118`.
- `ir.actions.report._render_qweb_pdf` override (`payslip_document_models.py:57-88`): if the slip's config has a `payslip_document`, it renders with ReportLab instead of wkhtmltopdf.
- `pb_payruns/models/payslip_report.py:10` patches `_run_wkhtmltopdf` for batch printing.
- Consumers: `pb_pay_delivery/models/payslip_delivery.py:22,125-141`, `pb_me_portal/controllers/portal.py:687`, `pb_payruns/models/hr_payslip_run.py:201`, `pb_hr_payroll_vietnam/models/hr_payslip_vietnam.py:505,590`.
- A layout builder that writes `payslip_layout_html` from code: `pb_payroll_mapping_vn/models/vn_payslip_layout.py`.

**Settings screen ("Payslip Studio")**: client action `pb_formula_studio.action_pb_formula_studio`, tag `pb_formula_studio`, registered at `static/src/js/formula_studio.js:6485`.
- Tile at :1319; `openPayslip()` :5194; data loads via `payslip_studio_data` (:5226).
- Theme getters and save `_saveTheme` :5271-5300. Import flow `openPsImport` / `psAnalyseTemplate` / `_psExtractPdf` / `_psExtractImage` :5361-5485. Rich editor `psOpenRich` :5577 and the `_psRich*` helpers :5639-6190.
- Designer component `static/src/js/payslip_document_designer.js` (template `pb_formula_studio.PayslipDocumentDesigner`), plus `payslip_document_tools.js`, `payslip_image_tools.js`, `payslip_table_tools.js`. Templates in `static/src/xml/studio.xml` (rich panel ~:2453-2553) and `payslip_document_designer.xml`.
- Server, in `models/pb_formula_studio.py`: `analyse_payslip_template` :12669 (uses `biz.doc.ocr._extract` :12727), `upload_payslip_content_image` :12895, `save_payslip_content` :12947, `save_payslip_theme` :13037, `preview_from_payslip` :2271.
- Server, in `models/payslip_document_studio.py`: `analyse_payslip_template` :120, `apply_payslip_template` :130, `payslip_studio_data` :165, `save_payslip_document` :206, `delete_payslip_template` :218.
- Preview PDF route: `pb_formula_studio/controllers/payslip_document.py:7` `/pb_formula_studio/payslip_document/preview/<config_id>`.

## 3. Other printable outputs

**`ir.actions.report` records in pb_* modules** (xml id, model, file):
- `pb_budget.action_report_budget_year`: `pb.budget.export` (`report/budget_report.xml:6`)
- `pb_comp_ben.action_report_run_summary`: `hr.payslip.run` (`report/run_summary_report.xml:6`)
- `pb_conduct.action_report_conduct_letter`: `pb.conduct.letter` (`report/conduct_letter_report.xml:6`, uses `external_layout`)
- `pb_hiring.action_report_hiring_offer`: `pb.hiring.offer` (`report/hiring_offer_report.xml:23`, `external_layout`, `t-out="o.rendered_html"` :48)
- `pb_hr_fullandfinal.action_report_full_and_final`: `hr.full.final.settlement` (`report/full_and_final_report.xml:5`)
- `pb_hr_govt.report_bhxh630_xlsx`, `report_bhxhdstk01_xlsx`, `report_bangke_d01_xlsx`, `report_giam_ld_xlsx`, `report_tang_ld_xlsx`: `pb.govt.report.wizard`, **xlsx** (`report/govt_report_actions.xml:5-41`)
- `pb_hr_payroll_analytics.action_report_personnel_costs`, `action_report_statutory_contrib`, `action_report_headcount` (`reports/hr_analytics_reports.xml:7,18,29`)
- `pb_hr_payroll_formula.action_report_payslip_themed`: `hr.payslip`; `action_report_shadow_certificate`: `hr.formula.shadow.run` (`report/shadow_certificate.xml:4`)
- `pb_hr_payroll_india.action_report_payslip_india` (`reports/payslip_report_india.xml:198`)
- `pb_hr_payroll_indonesia.action_report_payslip_indonesia` and `action_report_payslip_vietnam` (`views/hr_payroll_report_indonesia.xml:5,16`)
- `pb_hr_payroll_vietnam.action_report_payslip_vietnam` (`views/hr_payroll_report_vietnam.xml:4`)
- `pb_lifecycle.action_report_hr_letter`: `pb.hr.letter`
- `pb_payroll_ai_insights.action_report_payai_executive`: `payroll.ai.report.wizard`
- `pb_review_forms.action_report_review_form`: `pb.review.entry`
- `pb_tenants.action_report_tenant_invoice`: `pb.tenant.invoice`
- `pb_training.action_report_learning_record` (on `hr.employee`), `action_report_session_sheet`, `action_report_session_certificate` (on `pb.training.attendance`), `action_report_required_matrix`

**Outputs not built on `ir.actions.report`**:
- `pb_govt_reports` is a front door only; it has no PDF of its own (`models/pb_govt_reports.py:1-40`). Vietnam filings come out as the xlsx reports above.
- Country form filings and year-end certificates use **ReportLab** in `pb_form_lines/models/cert_pdf.py` (`build(spec)`), reusing the payslip fonts.
- `/my/tax-certificates/<id>/pdf` (`pb_me_tax_cert/controllers/portal.py:65`).
- `pb_explorer` exports CSV and XLSX only (`pb_explorer.py:2399`, `pb_explorer_schedule.py:402`).
- `pb_insights` says record-bound PDFs stay on their own forms (`module_insights.py:23`).
- Expense claims (`pb_me_expense`, `pb_expenses_hub`) have no PDF output, only receipt uploads.

## 4. Contracts and the contract drawer

**Model**: contracts are **`hr.contract`**. The root-level `hr_contract` module is an Odoo-authored back-port, `hr_contract/models/hr_contract.py:19`. `om_hr_payroll` and `pb_hr_payroll_base` depend on it (`om_hr_payroll/__manifest__.py:21`, `pb_hr_payroll_base/__manifest__.py:66`). Core `hr.version` also exists (`hr/models/hr_version.py:24`) and holds the versioned employee fields; `pb_employee_vault` audits both.

**Base fields** (`hr_contract.py:24-79`): `name, active, structure_type_id, employee_id, department_id, job_id, date_start, date_end, trial_date_end, resource_calendar_id, wage, contract_wage, notes (Html), state, company_id, company_country_id, country_code, contract_type_id, kanban_state, currency_id, permit_no, visa_no, visa_expire, hr_responsible_id, calendar_mismatch, first_contract_date`.

**Extended in**: `om_hr_payroll/models/hr_contract.py`, `pb_pay/models/hr_contract.py`, `pb_hr_payroll_formula/models/hr_contract.py`, `pb_hr_payroll_vietnam/models/hr_contract_vietnam.py`, `pb_hr_payroll_singapore/...`, `pb_hr_payroll_india/...`, `pb_payroll_mapping_vn/...`, `pb_form_studio_contracts/models/hr_contract.py`, `pb_schedule`, `pb_contract_lifecycle/models/hr_typing.py`. The drawer's term list `_TERMS` (`pb_contracts/models/pb_contract_360.py:82-114`) adds `struct_id, type_id, schedule_pay, pb_band_id, pb_position_pct, journal_id, location, costcenter, hirestatus, tupart, shuipart, dependents, tax_identification_number`.

**Drawer**: module `pb_contracts`.
- `static/src/js/contract_360.js`: `Contract360Drawer` :442, registered in the soft registry `pb_contracts_drawer` as `contract_360` :1602. Template `pb_contracts.Contract360Drawer` in `static/src/xml/contract_360.xml:183`.
- RPC facade `pb.contracts` (AbstractModel, `models/pb_contracts.py:48`): `get_contract_360` :498, `save_contract_360` :1711, `preview_contract_360` :1975 (all in `pb_contract_360.py`), and `run_contract_action` (`pb_contracts.py:498`, `LIFECYCLE={'set_running','terminate','cancel'}` :28).
- Header payload `next_actions` is built at `pb_contract_360.py:610`.
- **There is no print or letter button today.** Two candidate places:
  - the "Next step" action bar `div.pbc-acts` (`contract_360.xml:280-289`), driven by `runAction` (`contract_360.js:1522`) and the `RUNNABLE` method set
  - the footer `div.pbc-foot-rest` with the "Full form" button (`contract_360.xml:529-534`)
- Full-page client actions: `pb_contracts.action_pb_contracts` (tag `pb_contracts`) and `action_pb_contract_detail` (tag `pb_contract_detail`, `contract_detail.js:84`), in `views/pb_contracts_action.xml:3,8`. They are opened from `pb_employee_vault/static/src/js/employee_360.js:172`, `pb_people/static/src/js/people.js:150` and `pb_people_advanced/static/src/js/contract_wizard.js:121`.

## 5. Country packs

- `pb_pack_vn`, `pb_pack_id`, `pb_pack_sg`, `pb_pack_my`, `pb_pack_th`, `pb_pack_in` are **payroll only**. Each has `data/legislation_pack_<cc>.xml` (`hr.formula.legislation.pack` / `.item`), `data/config_template_<cc>.xml` (`hr.formula.config.template`), a `hooks.py` post-init certification (`certify_module_templates`, `pb_hr_payroll_formula/hooks.py`), and depends only on `pb_hr_payroll_formula`. No pack ships letter or document templates today.
- Per-country letter choice today:
  - name-based picking (`pb_hiring/models/offer.py:337`, with an "Offer letter — Vietnam" record)
  - `pb.hiring.cost.profile` (`country_id`, `letter_template_id`) in `pb_hiring/models/offer_cost.py:13-29`
- Other per-country data: `pb_form_lines/data/forms_{vn,vn_si,id,year_end_*,fund_*}.xml`, and the per-country payroll modules `pb_hr_payroll_<country>`.

## 6. Rich-text editors and live preview to reuse

**Rich text**:
- **The best one to copy** is the Payslip Studio editor (`pb_formula_studio/static/src/js/formula_studio.js:5577-6190`). It is a hand-built `contenteditable` (`.ps-rich-editor`, `studio.xml:2553`) using `document.execCommand` (:5857).
  - Placeholder chips are non-editable spans: `_psRichTokenHtml` :5666 and `_psRichMetaTokenHtml` :5686. `_psRichExpandTokens` :5692 turns stored tokens into chips.
  - Tokens are stored as inert `{{pb_component:..}}` / `{{pb_meta:..}}` text, so the HTML sanitizer can stay on.
  - It also handles images and tables, and saves via `save_payslip_content`.
- The Workflow studio message composer (`pb_lifecycle/static/workflow/templates.js:1-55`, a plain-JS iframe app, not OWL) has a `contenteditable` body, a formatting toolbar, and QWeb `t-out` fragments shown as chips. Server side: `pb_lifecycle/models/workflow_configuration.py` `template_detail` :75, `save_template` :102, `template_preview` :122, `template_samples` :137.
- The stock Odoo `widget="html"` appears only in form views (`pb_lifecycle/views/letter_views.xml:55`, `pb_training/views/authoring_studio.xml:274`). No pb_* OWL code imports `@html_editor` or `Wysiwyg`.

**Live preview with a real person or record**:
- The Workflow message composer previews with a real record. You pick a sample record and the server renders and sanitizes the result (`workflow_configuration.py:122-145`), shown in a sandboxed iframe (`templates.js:31,51`).
- Formula Studio uses `preview_from_payslip(config_id, payslip_id, anonymize)` (`pb_formula_studio.py:2271`; JS `personPayslipId` at `formula_studio.js:3514-3610`).
- The guided payroll setup has "Try with a real person" (`pb_blueprint/models/blueprint_tests.py:989-1040`, `static/src/js/step_test.js:534`).
- The letterhead preview in Settings → Company profile (`pb_settings/static/src/xml/company_profile.xml:266-300`, `company_profile.js`, tag `pb_company_profile`; model `pb.company.profile`, `pb_company_profile.py:158`).

## Gotchas

1. **Nothing in the app opens `pb_lifecycle.action_letter_template`.** It is referenced nowhere except its own definition: no menu, palette entry or Settings card. The `pb_me_letters` data comment says "Settings > Letters", but that card does not exist.
2. **Template lookup ignores company in several callers.** These search by `letter_type` only, as sudo:
   - `pb_pay_apply.py:427`
   - `job_change.py:1208`
   - `incentive.py:147`
   - `scale_raise.py:1367`

   Probation, contract lifecycle and PIP use fixed xmlids, so a company's reworded copy is ignored. Only `pb_me_letters` (`certificate.py:214`) and Hiring (`offer.py:337`) prefer the company's own template.
3. **Templates are created at runtime with `company_id=False` and English bodies** if none exist (`pb_pay_apply.py:440`, `job_change.py:1215-1240`, `scale_raise.py:1373-1384`).
4. **sudo usage differs.** `letter.py:200` renders with `report.sudo()`, while Hiring deliberately does not (`offer.py:465-479`, "R89"). Filing in the vault is sudo (`letter.py:231`), and every caller creates letters with `.sudo()`.
5. **Language is not set by most callers.** Only `pb_me_letters` sets `lang`, so the letter comes out in the language of whoever triggers it (approver, cron or the HR user). Body translations exist only in `pb_me_letters` .po files. `date` and `joining_date` default to ISO format unless the caller overrides them through `context_json`.
6. **Re-preparing a letter does not refresh the vault copy.** `_file_in_vault` returns early when `document_id` is set (`letter.py:229`), so the vault keeps the first PDF while `attachment_id` is replaced.
7. **`string.Template` limits.** Placeholder names must be identifiers (no `${employee.name}`), and `safe_substitute` turns `$$` into `$`. Values are escaped except the two narrow hatches (`pip/objectives`, `incentive/extra`). The template `body_html` is sanitized; `rendered_html` is not.
8. **Two placeholder systems already exist.** Letters use `${x}`; Payslip Studio uses `{{pb_component:id:mode}}` / `{{pb_meta:key}}`. Conduct letters use `${x}` in a plain-text `body`.
9. **Readability of `pb.hr.letter`.** Every lifecycle user can read every letter in their company, which is why `pb_conduct` and `pb_review_forms` bypass the engine. `pb_comp_ben` adds paired rules (`pb_comp_ben_security.xml:134-150`).
10. **Sending depends on `biz.approval.engine`** being installed (`letter.py:268-269`). Callers gate sending with their own flags (`P_MAIL`, `P_PROBATION_MAIL`, `P_LETTER_SEND`), and `pb_pip` and `pb_me_letters` never send.
11. **Payslip PDFs go through two engines.** They use wkhtmltopdf (QWeb) unless a visual `payslip_document` exists, in which case ReportLab draws them. The themed report uses `basic_layout` and its own paper format to avoid an empty header band.
12. **Odoo 19 reports need an explicit `ir.actions.report` record.** The `<report>` shortcut is gone (comment at `hr_letter_report.xml:4-7`).
