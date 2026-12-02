# FIELD AUDIT — employee "Full details" form: facts (read-only, 2026-11-19)

Brief: `FIELD_AUDIT_HANDOVER.md`. Engineering readers only (real model/module names used;
the white-label rule still binds any user-visible string a follow-up build adds).

Sources: code at `origin/19.1` = `ef422ae4a`; live server `Payobook19v2`, SELECT-only on
`rize`, `sudima`, `payobook` (2026-11-19, Sydney afternoon). No code changed, nothing
committed, no local database made. Counts only — no names, numbers or values recorded.
Spreadsheet (one row per box, readers with file:line, fill counts, verdict):
`outputs/field-audit-2026-11-20/employee_field_audit.xlsx` (never commit).

## 0. How the form was reconstructed

- `hr.view_employee_form` (id 1033 on rize) + its 31 active extension views, read from
  `ir_ui_view.arch_db->>'en_US'` on rize, composed in Odoo's order (children by
  `(priority, id)`, depth-first) with Odoo's own `odoo.tools.template_inheritance.apply_inheritance_specs`
  from the local 19.0 core checkout. sudima and payobook have the same 31 minus
  `pb_payroll_mapping_vn.view_employee_form_vn_payroll_facts` (module installed on rize only).
- 188 boxes listed (smart-button counters and `invisible="1"` helpers excluded; an x2many list
  is one row). Tabs found: Work, Resume, Certifications, Personal, Payroll (std, `hr.group_hr_manager`),
  Badges, Settings, Payroll Info, Employment profile, Tax details, Insurance (BH),
  Tax & Dependents, Payroll facts, plus the top block and "Absence policy assignment" below the tabs.
- `vietnam_tax_code`, `vietnam_social_insurance_number`, `vietnam_bank_*` are **not on this
  form at all** (grep of the combined arch: 0). They are read by the side panel
  (`pb_employee_vault/models/employee_details.py:130-142`), the VN social-insurance reports and the VN bank file — out of
  this list because the form does not show them.

## 1. Counts by verdict

| Verdict | All boxes | Standard core boxes | Ours |
|---|---|---|---|
| KEEP | 117 | 88 | 29 |
| HIDE BY COUNTRY | 40 | 0 | 40 (VN 27, ID 5, IN 5, SG 3) |
| REMOVE FROM SCREEN | 26 | 0 | 26 (all VN) |
| UNSURE | 5 | 0 | 5 |
| **Total** | **188** | 88 | 100 |

By tab (ours only where it matters):

| Tab | KEEP | HIDE BY COUNTRY | REMOVE FROM SCREEN | UNSURE |
|---|---|---|---|---|
| Work | 23 | 3 (`pb_safety_group` VN, `pb_posh_ic_member` IN, `pb_sg_experienced` SG) | – | – |
| Personal / Resume / Certifications / Payroll / Badges / top / header | 59 | – | – | – |
| Settings | 19 | – | – | – |
| Payroll Info | 3 (`date_of_joining`, `bank_name`, `account_number`) | 5 | 11 | – |
| Employment profile | 7 | 4 (NPWP, family card, 2× BPJS) | – | 2 |
| Tax details | 1 | 8 | – | – |
| Insurance (BH) | 1 (summary) | 10 | 10 | – |
| Tax & Dependents | 1 (summary) | 5 | 5 | – |
| Payroll facts (rize only) | – | 5 | – | 3 |
| Below the tabs | 3 | – | – | – |

REMOVE FROM SCREEN = nothing outside the box's own field definition + view (or its own on-screen
compute) reads it, 0 filled in all three databases, 0 import mappings. HIDE = something still reads
it, but only for one country's staff. Hiding means `invisible=`; **never drop a column** (see §5).

## 2. Where the owner's belief is WRONG (boxes still read today)

"The employee-form boxes are not used at all" is right for the 26 REMOVE boxes and for the
legacy Insurance/Tax boxes in practice, but these boxes ARE read:

| Box (tab) | Read by | Evidence |
|---|---|---|
| Payroll Country (Settings) | People list "Country of Work" filter; Time off leave types; Updates leave sheet; VN summary swap; side panel country groups; benefits; timezone default; 2 live rize schemes (IN "Country", SG "Country") | `pb_people/models/pb_people.py:307-309`; `pb_timeoff/models/pb_timeoff.py:114`; `pb_updates/models/updates_leave_desk.py:189,532`; `pb_employee_vault/models/employee_vietnam.py:69`; `employee_details.py:235`; `pb_comp_ben/models/benefit.py:103`; `pb_hr_payroll_formula/models/employee_work_timezone.py:96` |
| Account Number (Payroll Info) | People list KPI + "Payroll-ready" and "Bank details" filters, People cards, Home dashboard "paid with bank", joining checklist, side panel; written by the new-hire wizard | `pb_people.py:105,128,193,303,328-332,381-386,543`; `pb_dashboard/models/home_data.py:668-674`; `pb_onboarding/models/hr_employee.py:41,105-107`; `pb_people_advanced/models/people_wizards.py:108-109`. **rize: 0 of 229 filled while 194 have an approved bank account (`employee_bank_account_rel`) → those filters call everyone on rize "missing bank".** Bank files do NOT read it (`pb_pay_delivery/models/bank_export_wizard.py:106-157`, `payment_list.py:234-245`). |
| Bank (Payroll Info) | full-page bank badge, side panel, new-hire wizard writes | `pb_people.py:544`; `employee_details.py:128`; `people_wizards.py:110-111` |
| Date of Joining (Payroll Info) | 2 live rize schemes (VN `VNJOINED`, IN `INJOIN`), formula list, Updates sheets, side panel, People reports, YTD; pay file writes it from a "joining date" heading | `application_domain_sources.py:20`; `payroll_import_batch.py:3666-3672`; `pb_people_reports/models/people_reports.py:236,246` |
| Overtime Status, Fire Prevention Officer, Tham gia BHXH (Payroll Info) | payobook demo schemes "VPTQ Mid Cycle" / "VPTQ End Cycle" (state active) read them through import mappings (records lane: `pb_hr_payroll_formula/models/hr_payslip_formula.py:800-811`); Tham gia BHXH also = full-page "Insurance" badge; Overtime Status = VN payslip export column | live `hr_payslip_import_mapping` on payobook: 2 each; `pb_people.py:546`; `om_hr_payroll/models/hr_payslip.py:1657-1659` |
| Subject to PIT, Insurance Code (Payroll Info) | side panel VN group; full-page "Tax" badge | `employee_details.py:140,143`; `pb_people.py:545`; payobook demo 4,508 / 4,500 filled |
| NPWP, Family card, BPJS ×2 (Employment profile) | live rize ID scheme (formula source + mapping), Indonesian tax returns (NPWP), BPJS fund files, My Payobook Tax details, side panel | `pb_form_lines/models/reader.py:160-165`; `fund_id.py:14-15,26-27`; `pb_me_tax/controllers/portal.py:41`; rize 100 / 99 / 102 / 86 filled (all ID) |
| Tax details tab (PTKP, PAN, regime, UAN, ESI, SG residency, SHG fund) | Step 2 returns + fund files + My Payobook; formula sources `tax.*` exist (none used by a live scheme) | `reader.py:168-170,226-238,253-268`; `fund_in.py:21-23,36-38`; `pb_me_tax/models/formula_sources.py:36-43`. All 0 filled. |
| Dependents list + counts (Tax & Dependents) | rize: 1 active "Saved Employee dependent records" guided count; live VN scheme reads `vn_dependent_record_count` (1 source + 1 mapping); My Payobook family requests write the rows; Tax details check | `pb_hr_payroll_vietnam/models/dependent_count_source.py:19-79`; `pb_me_details/models/family.py:151-197`; `pb_me_tax/models/hr_employee.py:137-148,281-283`; rize 17 VN people with rows, payobook 2,453 |
| Residency Status (Tax & Dependents) | Vietnam tax returns where Payroll facts is not installed (sudima, payobook); side panel | `reader.py:191-199` |
| Tax resident (Payroll facts) | Vietnam tax returns (wins over Residency Status); side panel | `reader.py:196-197` |
| Work region, SI/HI/UI enrolled, SI enrolment status, Tax regime, Local employee, In insurance, Union member, Tax commitment | side panel VN group (display) | `employee_details.py:137-151` |
| Insurance policy, SI/HI/UI salary base, Exempt OA/OD | old "Contribution Analysis" screen (menu Payroll › Configuration › Vietnam Settings › Insurance exists on rize) — needs an insurance policy: 0 policies on rize/sudima, 2 on payobook, 0 employees linked anywhere | `pb_hr_payroll_vietnam/wizards/vietnam_insurance_analytics.py:180-284`; `models/hr_formula_config_analytics_vietnam.py:49-80` |
| Safety group / POSH / SG experienced (Work) | required-training rules + report | `pb_training/models/requirement.py:317-322,451,537,638`; `required_reports.py:246-255` |

**Where the owner IS right (same value already a contract component):** on rize VN running
contracts `VNSIJOIN` SI, `VNHIJOIN`, `VNUIJOIN` (61 each), `VNINSMODE`+`VNINSBASE` insurance salary
(61), `VNTAXMODE` (61), `VNREGISTER` registered dependants (61 lines, 20 non-zero), `VNTUFLAG` (51) /
`VNTUJOIN` (61) union, `VNPAYNAT` nationality class (61); rize ID contracts carry NPWP (`IDHCAS` 90),
family card (`IDHCAT` 89), BPJS numbers (`IDHCAU` 92, `IDHCAV` 77) — i.e. the ID identifiers are
held **twice** (employee box AND contract component). sudima and payobook carry no such
components. Every legacy VN default (`vn_work_region`='hcmc', `vn_si/hi/ui_enrolled`=True,
`vn_si_enrollment_status`='enrolled', `vn_tax_regime`='new', `vn_residency_status`='resident',
`pb_vn_is_local/in_insurance/tax_resident`=True) is untouched on 100% of active employees in all
three databases — nobody has ever edited those boxes.

## 3. Why India / Singapore staff see Vietnamese boxes (root cause)

`pb_hr_payroll_vietnam/views/vietnam_employee_form_extension.xml:16-130` puts the legacy groups
under `invisible="vn_uses_payroll_profile"`. `vn_uses_payroll_profile`
(`pb_hr_payroll_vietnam/models/hr_employee_payroll_profile.py:35,42-58`) is True only when
`pb.people._e360_vietnam` returns a profile, which requires `payroll_country == 'VN'`
(`pb_employee_vault/models/employee_vietnam.py:69`) AND an HR viewer (`_vault_is_hr`,
`pb_people_360.py:28-31`). So the swap is inverted for everyone else: **non-VN staff get the old
Vietnamese boxes**; VN staff viewed by a non-HR user too; and on sudima (Payroll Country empty for
all 651) every person gets the old boxes and nobody gets the summary. The Dependents group, Payroll
Info, Payroll facts, Tax details and Employment profile tabs have no country condition at all.

## 4. Hiding by Country of Work from a bridge module (no edit of the owning modules)

Field to test: **`payroll_country`** (stored Selection on `hr.employee`;
`pb_hr_payroll_base/models/hr_payroll_structure_base.py:266`, `selection_add`
`pb_hr_payroll_formula/models/employee_work_timezone.py:70`; no field `groups`). Fall back to the
company country so VN-only tenants whose staff have no Payroll Country (sudima, payobook) keep
their Vietnamese tabs: `company_country_code` (non-stored related `company_id.country_id.code`,
exists on rize `ir_model_fields`).

Expression per country: `invisible="(payroll_country or company_country_code) != 'VN'"` (or `'ID'`,
`'IN'`, `'SG'`). Add `<field name="payroll_country" invisible="1"/>` and
`<field name="company_country_code" invisible="1"/>` inside `//sheet` in the bridge view so the
expression never depends on the Settings page (that page carries `groups="hr.group_hr_user"`).

| Target | xpath (all `position="attributes"`, add `invisible`) | Owner of the view |
|---|---|---|
| Insurance (BH) tab | `//page[@name='vietnam_insurance']` → VN | `pb_hr_payroll_vietnam` `view_employee_form_vietnam_insurance` (`vietnam_employee_form_extension.xml:16`) |
| Tax & Dependents tab | `//page[@name='vietnam_tax']` → VN | same file `:77` |
| Payroll facts tab | `//page[@name='pb_vn_payroll_facts']` → VN | `pb_payroll_mapping_vn/views/hr_employee_views.xml:17` — **rize only**: this view must sit in a second bridge (or `auto_install` sub-module) that depends on `pb_payroll_mapping_vn`, or the xpath fails on sudima/payobook |
| Tax details groups | `//page[@name='pb_tax_details']//group[@string='Indonesia']` → ID, `[@string='India']` → IN, `[@string='Singapore']` → SG; the VN dependants alert `//field[@name='pb_vn_dependants_check']/..` → VN | `pb_me_tax/views/hr_views.xml:13-30` |
| Employment profile ID numbers | per field: `//field[@name='pb_npwp_number']`, `pb_family_card_number`, `pb_bpjs_employment_number`, `pb_bpjs_health_number` → ID (the group also holds Visa status, which is general). Page has no `name`: `//page[@string='Employment profile']` | `pb_employee_vault/views/payroll_profile_views.xml:8` |
| Payroll Info VN boxes | `//page[@name='payroll_info']//field[@name='overtime_status']` etc. (5 HIDE) → VN; the 11 REMOVE boxes → `invisible="1"` | `pb_hr_payroll_formula/views/hr_employee_views.xml:20-46` |
| Work tab training boxes | `//field[@name='pb_safety_group']` VN, `pb_posh_ic_member` IN, `pb_sg_experienced` SG | `pb_training` `view_employee_form_training_rules` (`views/requirement_views.xml:104`) |
| Insurance/Tax REMOVE boxes | per field `invisible="1"` (they already sit inside groups hidden by `vn_uses_payroll_profile`) | `pb_hr_payroll_vietnam` |

Precedents: `pb_pay_delivery` `view_employee_form_pb_other_name` priority 95 (`views/bank_layout_views.xml:14-32`),
`pb_me_tax/views/hr_views.xml:7-32`; page-level `invisible` already used by core
(`hr_skills` Certifications page `invisible="not display_certification_page"`). Use a priority
> 110 so the bridge applies after `pb_payroll_mapping_vn` (110) and `pb_hr_payroll_vietnam` (100).
Note: the drawer gates differently (`_e360_gate`, `employee_details.py:233-239`: Payroll Country OR
nationality, plus "typed-in evidence"); the form rule above is Payroll Country → company country.
Decide one rule for both.

## 5. "Date of Joining shows 'May 11' without the year"

- Box: `date_of_joining` (plain `fields.Date`, `pb_hr_payroll_formula/models/hr_employee.py:31`),
  placed with no widget/options at `pb_hr_payroll_formula/views/hr_employee_views.xml:23`.
- Cause: Odoo 19 core. `DateTimeField.getFormattedValue` (server
  `addons/web/static/src/views/fields/datetime/datetime_field.js:230-238`) → `formatDate`
  (`views/fields/formatters.js:86-91`) → when the `numeric` option is off it calls
  `toLocaleDateString` (`core/l10n/dates.js:444-453`), which **deletes the year when it is the
  current year**. 38 of the 101 rize joining dates are in 2026, so they read "May 11"; older ones
  read "May 11, 2019". Same behaviour on every date box (e.g. Payroll tab contract start).
- Smallest fix: in the bridge view, `//field[@name='date_of_joining']` `position="attributes"` →
  `<attribute name="options">{'numeric': true}</attribute>` (shows the language date format:
  `%m/%d/%Y` en_US, `%d/%m/%Y` vi_VN / id_ID on rize). App-wide alternative: one JS `patch` of
  `formatDate` in a theme module — larger, affects every date.

## 6. Country of Work — precise answer

- **Stored in** `hr.employee.payroll_country` (label on the form "Payroll Country", Settings tab ›
  "Work timezone"; definition `pb_hr_payroll_base/models/hr_payroll_structure_base.py:266`,
  extra choices TH/KH/PH `employee_work_timezone.py:70`). It is a typed value on the employee,
  not derived from company, scheme or work address. (A separate `hr.contract.payroll_country`
  exists for contract currency, `hr_payroll_structure_base.py:279`; rize: 48 running VN contracts
  have it empty.)
- **People list counts**: spec `pb_people.py:307-309` (`type 'selection'`, `path 'payroll_country'`,
  `none_label 'Not recorded'`), base domain = active employees of the allowed companies
  (`pb_people.py:275-279`), counted by `_read_group(domain, ['payroll_country'], ['__count'])`
  (`pb_filter_kit/models/filter_mixin.py:355-364`). Live rize reproduces exactly: VN 70, ID 126,
  IN 29, SG 2, empty 2 (one company).
- **The 2 "Not recorded"**: both are employee records attached to internal staff logins (name and
  contact = the login's), created by an admin (Aug and Oct 2026), **no contract, no payslip, no
  badge/employee code, no pay-file reference** — not payroll people. Nationality empty; work
  address VN.
- **How Excel fills it on rize**
  1. Pay data file, new person: when the import CREATES an employee it sets Payroll Country =
     the scheme's country, whatever the file says (`payroll_import_batch.py:1814-1815`). It does
     not update existing people.
  2. Pay data file, mapping: India scheme 7119 item "Country" (`INHCB`, sheet "Consolidated",
     column AY) and Singapore scheme 7120 item "Country" (`SGCOUNTRY`, "Consolidated", column B)
     are mapped to Payroll Country (`hr_payslip_import_mapping`, 2 live of 4) and are formula
     sources `employee.payroll_country`. The Vietnam (7118) and Indonesia (7121) schemes have no
     such mapping.
  3. Updates sheets / Records "Master records": Payroll Country is a column (heading = its label
     "Payroll Country"), grouped under "Pay and contract" (`application_domain_sources.py:23` →
     `pb_records/models/master_records.py:12-20`; `pb_records/models/records_approval.py:60-63`).
  4. NOT filled by: the New joiners sheet (`pb_updates/models/updates_joiners.py:69-84` has no
     country column for it), the new-hire wizard, or the legacy employee import wizard (writes a
     non-existent `payroll_country_code`, `pb_hr_payroll_base/wizards/employee_import_wizard.py:650`).
     A VN or ID joiner added through the Updates sheet therefore stays "Not recorded" until HR sets it.
- **Does anything on the form already use it to show/hide?** Only indirectly: the Insurance (BH)
  and Tax & Dependents summaries via `vn_uses_payroll_profile` (§3). Nothing else on the form tests it.
- **Other "country" rules that disagree** (decide one):
  scheme items "Country of Work" (`VNHCV`/`INHCV`/`IDHCV`/`SGHCV`) are bound to
  `employee.work_country` = work location's address country (`application_domain_sources.py:49`);
  on rize work location is set for 27 people only and is Vietnam for 26 India staff — last-30-day
  India payslips carry "Vietnam" in that item on 27 slips (the item feeds no formula and is not on
  the payslip). Contract components "Country of Work" agree with Payroll Country for all 196 people
  with a running contract. Fixed-term / trial rules use work address → nationality → company
  (`pb_contract_rules/models/contract_rule.py:81-93`; rize work address is VN for everyone).
  Time off uses absence policy → Payroll Country → company (`pb_timeoff.py:109-116`).
- sudima (651) and payobook (4,581): Payroll Country empty for everyone → all "Not recorded".

## 7. Dangerous / careful

- **Never drop these columns.** `hr.payslip.import.mapping.target_field_id` is
  `ondelete='cascade'` (`payslip_import_mapping.py:56-63`): deleting `fire_prevention_officer`,
  `overtime_status`, `tham_gia_bhxh` would silently delete payobook's live mappings and change
  those demo schemes. Same for every mapped vault / VN field on rize. Hide only.
- Contribution Summary (`vn_employer_insurance_cost`, `vn_employee_insurance_cost`,
  `vn_total_insurance_contribution`), `vn_personal_tax_rate`, `vn_monthly_tax_allowance`,
  `vn_dependent_tax_allowance`, `vn_eligible_dependent_count`, `vn_dependent_record_count`:
  computed, **not stored** (`ir_model_fields.store=false`; computes
  `hr_employee_vietnam.py:234-294`, `dependent_count_source.py:13-16`). They feed no stored total;
  the summary shows 0 because no employee has an insurance policy. Safe to hide.
- Constraints: none of the audited country boxes is required or constrained. On the form:
  `pb_clock_code` unique per company (`pb_clock/models/hr_employee.py:17`); dependant rows require
  name/relationship/status and check dates (`vietnam_employee_dependent.py:24-37,104-115`);
  `vietnam_work_permit_*` constraint (`hr_employee_vietnam.py:302`) is on fields not on this form.
- Defaults keep being written when boxes are hidden: `pb_vn_tax_resident` default True still
  feeds the VN tax returns for VN staff — correct; for other countries nothing reads it.
- `vn_residency_status` must stay reachable for VN staff on sudima/payobook (it is the tax-return
  residency source there, `reader.py:198-199`).
- `vn_dependent_record_count` (all saved rows, incl. pending) ≠ contract `VNREGISTER`
  (registered); the live rize VN scheme reads the former via formula source + mapping (S2F-5).
- Scope gaps: `p0clone` and `payobook_template` not checked (brief: rize, sudima, payobook only).
  Whether the "Contribution Analysis" menu is visible on the rail was not rendered.

## 8. UNSURE (what settles each)

| Box | Settles it |
|---|---|
| Position reference, Emergency contact relationship (Employment profile) | In the formula list + Updates sheets; mappings only on retired/draft rize schemes; 0 filled. Owner: will Rize send these in a file? No → REMOVE FROM SCREEN. |
| Family / private / dependants health cover (Payroll facts) | Only a mapping on 1 retired rize scheme; 0 ticked. Owner confirms the Vietnam mapping tool (`pb_payroll_mapping_vn` `pb_apply_vn_mapping`) will not be re-applied → REMOVE FROM SCREEN. |
