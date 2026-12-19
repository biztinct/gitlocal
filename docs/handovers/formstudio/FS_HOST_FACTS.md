# FS-F — host-seam facts for the Form builder (verified 2026-11-19)

Read at `origin/19.1` = `ef422ae4a` (fetched 2026-11-19). All `file:line` are at that
commit. Server = `Payobook19v2`, `/odoo/odoo-server/addons`, read-only (sudo cat / python
hash). Supersedes design §1.3 / §1.4 line numbers. Engineering readers only.

## 0. Server vs origin/19.1 — THE LEDGER'S PREMISE NO LONGER HOLDS

Tree hash (sha256 over sorted relative path + file sha, skipping `__pycache__`, `*.pyc`,
`.DS_Store`) of **every custom module on the server (192 dirs) that exists at origin/19.1**:

| Module | origin/19.1 | server | tree |
|---|---|---|---|
| pb_people | 19.0.1.3.3 | 19.0.1.3.3 | **identical** |
| pb_employee_vault | 19.0.1.6.2 | 19.0.1.6.2 | **identical** |
| pb_scheme_map | 19.0.2.5.6 | 19.0.2.5.6 | **identical** |
| pb_contracts 1.15.0, pb_filter_kit 1.4.0, pb_updates 1.8.0, pb_records 1.10.2, pb_payruns 3.6.0, pb_me_tax 1.0.1, pb_me_details 1.0.1, pb_me_portal 3.8.0, pb_pay_delivery 1.9.0, pb_formula_studio 1.214.0, pb_hr_payroll_formula 1.169.0, pb_explorer 2.7.0, biz_access 1.13.0, pb_job_change, hr_contract, om_hr_payroll … | = | = | identical |
| pb_tenants 2.5.1 | | | differs: only `tools/nginx/pb-domains/*rize.farm*` (hrms vs people domain conf) — irrelevant |
| pb_clock 1.4.3 | | | 56 vs 57 files — irrelevant |

- No module is newer on the server than origin/19.1. Four stray non-module files sit in the
  addons root (`formula_studio.js`, `mapping.scss`, `pb_formula_studio.py`,
  `test_mapping_catalogue.py`) — not loaded, ignore.
- Note: the MAIN checkout's current branch (`wdgap-s2f`, HEAD `0fd5e25d5`) is NOT origin/19.1
  (its vault manifest says 1.6.0). Builders must branch from `origin/19.1`, never the main
  checkout's HEAD.
- So the "Codex has newer live versions" reason for the no-edit rule is stale as of today.
  The rule itself (reach them by `_inherit` / `patch` / `t-inherit`) still works for every
  seam below — see §A.4 — except where noted.

## A. Employee screens

### A.1 Where each screen gets its payload
| Screen (screen words) | Client | Server payload | Write path |
|---|---|---|---|
| People list (roster) | `pb_people/static/src/js/people.js:22` `PbPeople`, action tag `pb_people` (:301) | `pb.people.get_roster_page` `pb_people/models/pb_people.py:448` → `_roster_row` :408 (fixed dict) | `bulk_apply` :472 (department only) |
| Employee full page (client action `pb_employee_detail`) | `pb_people/static/src/js/employee_detail.js:11`, template `pb_people.PbEmployeeDetail` | `get_employee_detail` `pb_people.py:487-~560` (fixed dict: header, `contract`, `pipeline`, `statutory`, `counts`) | read-only; "Advanced form" opens native `hr.employee` form (`employee_detail.js:66`) |
| Side panel (drawer) | `pb_employee_vault/static/src/js/employee_360.js:22` `Employee360Drawer`, registered `pb_people_drawer` :330 | `get_employee_360` `pb_employee_vault/models/pb_people_360.py:96` → `profile` = `get_employee_detail` (:102) + `details` = `_e360_details` (:116) + documents/timeline | read-only by owner ruling (`employee_details.py:4-7`) |
| Side panel tabs | XML `pb_employee_vault/static/src/xml/employee_360.xml:61-77`: Profile · Personal · Job · Pay & tax · Documents · Timeline | Personal/Job/Pay & tax = `_e360_details` `employee_details.py:242-285`, driven by `_SPEC` table `employee_details.py:35-181`; Vietnam groups from `_e360_vietnam` `employee_vietnam.py:68` | — |
| "Full details" button | `employee_360.js:131 openFull` → `act_window` `hr.employee` form, `target: current` | **native `hr.view_employee_form`**, which is `vu-form-native` (stock look): `pb_theme/views/vu_native_forms.xml:10-17` | native form save |

- The full page (`pb_employee_detail`) is now mostly a fallback: the roster opens the drawer
  whenever the vault is installed (`people.js:292`). Still opened from contract full page
  (`pb_contracts/static/src/js/contract_detail.js:76`), org chart (`orgchart.js:1058`),
  onboarding / contract wizards (`pb_people_advanced/.../onboard_wizard.js:94`,
  `contract_wizard.js:124`).
- Side panel group payload shape (what the template draws generically,
  `employee_360.xml:152-172`): `{key, title, icon, note?, rows:[{key,label,value,empty}], filled}`
  per tab `'personal'|'job'|'pay'`. Values are display STRINGS (server-formatted). `icon`
  must be a name known to `pb_employee_vault/static/src/js/pev_icons.js` `ic()`.
- `_e360_details` uses `emp.fields_get(...)` (`employee_details.py:246`) → group-restricted
  fields the reader cannot see are already dropped (design §2.3 holds here). Money masked
  for non-payroll-managers (`_e360_value` :222-228; `_vault_unmask_wage` `pb_people_360.py:38`).
- Drawer gate: HR only (`_require_hr` `pb_people_360.py:41`; groups :16-19).

### A.2 Extension points usable from ANOTHER module (no edit of pb_people / pb_employee_vault)
| Seam | Kind | Where | Use for Form builder |
|---|---|---|---|
| `pb.people._e360_details(emp, unmask, vietnam=None)` | Python `_inherit='pb.people'`, call `super()`, append groups to `tabs['personal'|'job'|'pay']` | `employee_details.py:242` | **custom fields in the side panel with NO JS change** (template loops groups generically) |
| `pb.people.get_employee_360(employee_id)` | Python `_inherit`, `super()` then add a key (e.g. `custom_sections`) | `pb_people_360.py:96` | own tab / editable grid payload |
| `pb.people.get_employee_detail(emp_id)` | Python `_inherit` + `super()` | `pb_people.py:487` | full page; NB it is ALSO the drawer's `profile` — anything added shows up in both payloads |
| `Employee360Drawer` | JS `patch(Employee360Drawer.prototype, …)`, import `@pb_employee_vault/js/employee_360` | `employee_360.js:22` (exported) | add a tab: patch `setTab`/getters + template |
| `pb_employee_vault.Employee360Drawer` | QWeb `t-inherit … t-inherit-mode="extension"` | tab buttons `employee_360.xml:61-77`, tab bodies :86/:152/:180/:231, header buttons `.pev-head-side > button.pev-full` :34 | new "Company details" tab button + body; wand button in the header |
| `pb_employee_360_chips` registry | JS registry, component gets `{empId, onOpenContract?}` (`employee_360.js:63-106`) | used by 8 modules: fillin, pb_scheme_map, pb_workseg, pb_pay_scales, pb_pay_delivery, pb_training, pb_job_change | one-line chips only — not a section seam |
| `pb_people_drawer` registry | single occupant (vault fills it) | `people.js:63`, `employee_360.js:330` | do NOT use |
| `PbEmployeeDetail` / `pb_people.PbEmployeeDetail` | `patch` + `t-inherit` | `employee_detail.js:11`, `pb_people/static/src/xml/employee_detail.xml` | full page section |
| `PbPeople` (roster) | `patch(PbPeople.prototype)` precedent `pb_agency_staff/static/src/js/agency_staff_patches.js:44` | `people.js:22` | Columns button / table mode |
| `pb.people._pbf_spec()` | Python `_inherit` + `super()`, append filter sections `{key,label,icon,group,type,path,…}` | `pb_people.py:301` | filter by a custom field |
| Native employee form | `ir.ui.view` inherit of `hr.view_employee_form` (`//notebook` page) | precedent `pb_me_tax/views/hr_views.xml:7-32` | "Full details" (stock look, vu-form-native) |
| People hub lenses | `registry.category(PEOPLE_LENSES)` from `@pb_people_hub/js/people_hub` | precedent `pb_me_details/static/src/js/family_lens.js:128` | a whole new People tab (not needed) |

### A.3 Precedents to clone (how recent work reached these screens from outside)
| Precedent | What it did | Clean from outside? |
|---|---|---|
| `pb_job_change` (S8) | `patch(Employee360Drawer.prototype)` `pb_job_change/static/src/js/job_change_patches.js:51` + `t-inherit="pb_employee_vault.Employee360Drawer"` extension, xpath on `//div[hasclass('pev-head-side')]/button[hasclass('pev-full')][1]` (`static/src/xml/job_change_patches.xml:9-15`) + chip :92 | **yes — THE pattern to clone for a drawer tab / wand button** |
| `pb_pay_delivery` bank "another person's name" | (1) chip `other_name_chip.js:68` into `pb_employee_360_chips`, data from `hr.employee.pb_other_name_state` (`models/other_name.py:150`); (2) native form note: view `view_employee_form_pb_other_name` priority 95, xpath `//div[hasclass('pb-bank-ro-note')]/..` after (`views/bank_layout_views.xml:14-32`) | yes |
| `pb_me_tax` India / Singapore | (1) Full details = native form page "Tax details" (`pb_me_tax/views/hr_views.xml:12-19`) — from outside; (2) side panel rows **were added by EDITING the vault's `_SPEC`** (`employee_details.py:162-174`, comment "WDGAP S2-D … skipped where that module is not installed") — NOT from outside; (3) formula sources via `hr.formula.config` `_inherit` (`pb_me_tax/models/formula_sources.py:47-80`) | partly — the drawer part was an in-place edit; Form builder must use the `_e360_details` override instead |
| `pb_me_details` | own `/my/details` controller + family lens on People hub (`family_lens.js:128`); `pb_me_tax` extends it by subclassing `PbMeDetailsPortal` (`pb_me_tax/controllers/portal.py:31`) | yes |

### A.4 Gotchas for the employee host
- `_SPEC` is a module-level list; do not monkey-patch it — override `_e360_details`.
- The drawer is read-only by owner ruling; editing custom fields in the drawer is a NEW
  behaviour (needs an owner nod) — or keep the drawer read-only and edit via the wand / a
  "Company details" tab with its own save calling `pb.form.studio.write_values`.
- `pb_scheme_map/tests/test_static_contract.py:248-256` and
  `pb_workseg/tests/test_static_contract.py:244-248` assert on the vault's source text —
  another reason not to edit vault files.

## B. Contract screens

### B.1 Contract side panel (`pb_contracts`, 19.0.1.15.0) — current lines
| Item | origin/19.1 | Design said (11-01) |
|---|---|---|
| `_M2O_WHITELIST` (set) | `pb_contracts/models/pb_contract_360.py:58-61` (+ `pb.pay.band`, `account.journal`) | :58-61 |
| `_TERM_GROUPS` money/dates/place/rules | :63-68; labels `term_group_label` :71-78 | :63 |
| `_TERMS` `(group, field, label, kind, hint, optional)` | :82-115 | :63-115 |
| Read gate / write gate | `_cd_may_read` :230; `_cd_may_write` :245 (needs `hr_contract.group_hr_contract_manager` :252 + `check_access('write')`) | :252 |
| `get_contract_360` → `_cd_payload` | :498 → :545 (`header, terms, readiness, components, history`) | — |
| `_cd_terms` | :633-654 — loops `_TERMS`, skips fields not in `hr.contract._fields` | :633 |
| `_cd_field_entry` | :677-738; kinds handled: `money, readonly, integer, number, date, select, toggle, m2o`, else text | :633-736 |
| `_cd_writable_map` | :1316-1322 — **built from `_cd_terms` output** | :1213 |
| `_cd_judge` | :1325-1359; unknown key → refusal | :1176 |
| `_cd_coerce_term` | :1362-1444 | :1213-1295 |
| `save_contract_360` | :1711; terms written in place :1745-1756 | :1562 |
| `_cd_propose` (approval hold) | :1819 — **every term save is routed through contract approval when a route is published** | not in design |
| `preview_contract_360` | :1975 | — |
| `lookup_contract_m2o` | :1998; refuses comodel not in `_M2O_WHITELIST` (:2000) | — |
| `CdEditor` | `pb_contracts/static/src/js/contract_360.js:305` (exported), template `contract_360.xml:65-~125`; props `{entry, value, currency, onCommit, onCancel, onMove?, lookup?, anchorEl?, resting?}` | design called it a "nine-way switch section renderer" |

- `CdEditor` today is a **single-cell inline editor** (one entry at a time: toggle :69,
  select :79, m2o :85, date :91, money :96, number/integer :103, else text), NOT a section
  renderer. The section loop + read display is inside `Contract360Drawer`'s Terms tab
  (`contract_360.xml:264-~345`, CdEditor mounted at :306). `PbFieldGrid` must clone BOTH
  (the Terms-tab loop for display + CdEditor for the edit cell).
- Kind gaps vs Form builder types: no `boolean` kind (`toggle` reads
  `_description_selection` → would break on a Boolean field), no long text, no file, no
  datetime.

### B.2 Smallest seam for custom contract fields (from another module)
`_inherit='pb.contracts'`, override `_cd_terms(contract, symbol, can_write, unmask)`:
`super()` + append a group `{'key':'custom','label':…,'fields':[entry…]}` (entries shaped like
`_cd_field_entry`). Because `_cd_writable_map` (:1316) and therefore `_cd_judge` / `save` /
`preview` all read `_cd_terms`, the write whitelist follows automatically. Also override
`_cd_field_entry` / `_cd_coerce_term` for new kinds, and `lookup_contract_m2o` to allow
comodels from field meta (the whitelist is a module constant — override the method, don't
mutate the set). Client: the Terms tab iterates `d.terms` groups, so a new group renders
with no JS change for existing kinds.

### B.3 Contract full page and what changed since the design
- Full page: client action `pb_contract_detail` `contract_detail.js:11/84`, payload
  `get_contract_detail` `pb_contracts/models/pb_contracts.py:442` (fixed dict); "Advanced
  form" = native `hr.contract` form (`contract_detail.js:79`), `vu-form-native`
  (`vu_native_forms.xml:22-29`). Renew button → `pb_contract_wizard` (`contract_detail.js:72`).
- Drawer tabs: `TABS = ["terms","components","history"]` (`contract_360.js:43`); a `tab` prop
  opens on a given tab (FILLIN, :448-463). Drawer reached from People/employee panel via
  soft registry `pb_contracts_drawer` (:1602; `employee_360.js:152-166`).
- Scope tabs: `_cd_scope` :773 (components per pay scheme); components payload :1024.
- FILLIN review: `cd_fillin_check` :883; board side `pb_contracts.py:226-355`
  (`_fillin_*`, `fillin_check_all`).
- Contract approval (P7): `_cd_propose` :1819; model in `pb_contracts/models/contract_approval.py`.
- Renewals: wizard `pb.people.contract.wizard.create_contract`
  `pb_people_advanced/models/people_wizards.py:337-401` builds `cvals` from an explicit
  key list (+ VN kind / treatment / `pb_renewed_from_id` :398) → **custom fields are NOT
  carried** to the renewed contract by this path. `pb_renewed_from_id` defined in
  `pb_contract_lifecycle/models/hr_typing.py:324`.
- Import-driven replacement contract: `contract.copy({...})`
  `pb_hr_payroll_formula/models/payroll_import_batch.py:5330` → custom fields ARE carried
  if `copied=True` (see F).

## C. Lists

| List | Today | Column model? |
|---|---|---|
| People list | **card grid** (`pb_people/static/src/xml/people.xml:63` `.ppl-card`), inside `PbFilterLayout` :61 | none |
| Contracts board | **card grid** (`pb_contracts/static/src/xml/contracts.xml:63`) | none |
| Pay runs board | lanes of cards (`payruns.xml:158`) + a **fixed `<th>` table** list mode `payruns.xml:198-206` | none |
| Records Desk | **real column grid**: `visibleColumns` (`records_desk.xml:347,415,459`); columns = picked field cards; chooser persisted in **localStorage** `pb_records.fields.<config>` / `pb_records.column_order.<config>` (`records_desk.js:46-47,250-267`) | client-only |

- `pb.filter.view` (`pb_filter_kit/models/filter_view.py:14-28`): `name, screen, user_id,
  shared, filters (Json), search_text, sequence`. **No `columns` field.** API `pbf_save`
  :38, `pbf_update` :51, `pbf_delete`. Saved `filters` JSON is keyed by spec section key →
  a custom-field filter in a saved view is a delete blocker.
- `pb.filter.mixin` `filter_mixin.py:49` — `_pbf_spec` (:68) is the per-board filter seam
  (People `pb_people.py:301`, Contracts `pb_contracts.py:165`).
- Updates sheets (`pb_updates` 1.8.0): `pb.updates.desk._catalogue` `updates_desk.py:161-211`
  = `pb.records.desk.get_fields(0)` (Master records mode) relabelled into topics;
  card ids `f:<model>:<field>`; `download_sheet` :285, `read_columns` :382, `review` :546,
  `apply` :872 → `Desk.apply_changes`. **Custom fields appear in the Updates sheets
  automatically once they are in Records' `_master_fields`** (one seam, see D).

## D. Reach — design §1.4 re-verified

| Consumer | Dynamic? | Seam (origin/19.1) | Smallest change |
|---|---|---|---|
| Mapping Studio destinations | **yes** | `_ec_right_items` `pb_formula_studio/models/pb_formula_studio.py:10852` searches `ir.model.fields` (domain `_ec_catalogue_domain` :10834-10850 = model + `_EC_TTYPES` :10220), filtered by `_ec_is_mappable` :10554; lanes `_EC_LANES` :10275, fallback `_EC_FALLBACK_LANE` :10307 | none — `x_pbfs_*` lands in "Other employee/contract fields". `binary` (file) is not in `_EC_TTYPES` → file fields never appear (fine). Optional: a lane entry |
| Mapping-based import (`hr.payslip.import.mapping.target_field_id`) | yes | `pb_hr_payroll_formula/models/payslip_import_mapping.py:56-63` (domain readonly=False) | none. **`ondelete='cascade'` (:59): deleting a custom field silently deletes its mapping rows** → must be a `delete_field` blocker |
| Formula input sources | **no** (curated) | `EMPLOYEE_FIELDS` `application_domain_sources.py:19-37`, `CONTRACT_FIELDS` :39-44; catalogue `_application_source_catalogue` :161; values `_application_domain_values` :216 → `_application_domain_value` which re-checks `name not in allowed` (:272) | clone `pb_me_tax/models/formula_sources.py:47-80`: `_inherit='hr.formula.config'`, add keys under an OWN prefix (e.g. `custom.<field>`) in both `_application_source_catalogue` and `_application_domain_values` (using `checked_read`/`readable_field`). Do NOT reuse `employee.`/`contract.` prefixes — the value path refuses names not in the tuples |
| Records master fields (+ Updates sheets) | no (curated) | `_master_fields` `pb_records/models/master_records.py:12-20` (built from the two tuples above); `_mappings` :36-55 honours `field.groups`; writes `pb_records_desk.py:1705`, coercion `_coerce` :1304, gate `_may_write` :136 | `_inherit='pb.records.desk'`, override `_master_fields` → append `x_pbfs_*` (both Records and Updates pick it up) |
| Records scheme cards | yes, via mappings | `_cards` `pb_records_desk.py:280` | none (a mapped custom field shows) |
| Explorer | no | `_MEASURES` `pb_explorer/models/pb_explorer.py:67`, `_DIMENSIONS` :119-151 over `pb.fact.emp` (`pb_fact.py:188`, fixed snapshot columns); `export_csv` :2180 | later phase: a `derive`-style dimension joining `employee_id` → current value (not as-of-run), or a new fact column + rebuild |
| Access catalogue | no (static) | `RESOURCES` `biz_access/models/studio_catalogue.py:37-62`; `_CATALOGUE_FIELD_NAMES` frozen at import `studio_policy.py:21`; unknown fields default to `'edit'` under the record policy (`_studio_field_allowed` :124-140) | no seam from outside (module constant + frozenset) → needs a hook in biz_access (allowed module). Until then custom fields follow record-level policy; `vis` → `groups` still enforced by the ORM |
| Updates sheets | via Records master | see C | same as Records |
| /my "My details" | no | controller `PbMeDetailsPortal._pbmd_overview` `pb_me_details/controllers/portal.py:88-146`, route :193, template `pb_me_details.portal_my_details` | subclass `PbMeDetailsPortal` (precedent `pb_me_tax/controllers/portal.py:31`), override `_pbmd_overview` (+`super()`) adding a `custom` list, template inherit of `portal_my_details`. **`_ess_employee` returns a sudo record (`pb_me_portal/controllers/portal.py:55-64`) → groups do NOT filter; the code must pick `vis='all'` fields itself (R3)** |
| Employee import wizard (legacy) | no | fixed Selection `pb_hr_payroll_base/wizards/employee_import_wizard.py` | leave |

## E. "Being worked out" signal for a pay run

- **There is no server-side "computing" state or lock on a pay run.** `hr.payslip.run.state`
  = `draft, level1, level2, done, cancel` (`om_hr_payroll/models/hr_payslip.py:971-977`);
  payslip state = `draft, verify, level1, level2, done, cancel` (:53-59).
- Compute is client-driven in chunks: `pb.payrun.wizard.prepare_run`
  `pb_payrun_wizard/models/pb_payrun_wizard.py:1557`, then the browser calls
  `compute_batch` (:1667, `@runner_only`) per chunk; each chunk is its own transaction and
  calls `compute_sheet()` (:1733). Nothing is written to mark "in progress".
- In-house convention for "being worked out" = **payslip state in `('draft','verify')`**:
  `COMPUTING_STATES` in `pb_time_pay/models/time_pay.py:75` and
  `pb_expense_payroll/models/common.py:32`. Leave cut-off uses "any run for that month not
  in draft" (`pb_timeoff/models/hr_leave_approval.py:136-152`).
- Suggested FS-1 guard (decide in FS-1): refuse `create_field`/`delete_field` when any
  `hr.payslip` with state in `COMPUTING_STATES` and `payslip_run_id.state='draft'` was
  written in the last N minutes (a chunk in flight), AND run the DDL with
  `SET LOCAL lock_timeout` so an `ALTER TABLE` waiting behind a compute chunk fails fast
  instead of queueing every reader of `hr_employee` / `hr_contract`. "Any draft run exists"
  alone is likely true almost always (draft runs linger) — too blunt.

## F. Risks — real columns on `hr.employee` / the contract model

| Risk | Fact | Consequence |
|---|---|---|
| Which contract model | `hr.contract` is a real, standalone model from OUR ported module `hr_contract` (19.0.1.0.0, `hr_contract/models/hr_contract.py:18-21`, `_inherit mail.thread`), deployed as custom on the server; standard Odoo 19 also has `hr.version`. pb_* code uses `hr.contract` everywhere | custom contract fields go on `hr.contract`. Never offer `hr.version` |
| `hr.employee` `_inherits` `hr.version` | server `hr/models/hr_employee.py:43` | a field created on `hr.version` would surface on `hr.employee` too (`init_models` on `_inherits` descendants, `ir_model.py:1056`) and be per-version. Create on `hr.employee` only (not versioned — one value per person) |
| Copy-on-duplicate | `ir.model.fields.copied` defaults **True** for non-o2m manual fields (`ir_model.py:617-619`) | design's `copied=False` must be set explicitly; decide: should a custom contract field follow the import-driven `contract.copy()` (`payroll_import_batch.py:5330`)? The renewal wizard never carries it (B.3) — the two paths disagree unless the renewal wizard is extended (`_inherit 'pb.people.contract.wizard'`, `create_contract` :337) |
| SQL views | no `SELECT *` in any pb_/biz_/om_ module. `hr.contract.history` view (`hr_contract/report/hr_contract_history.py:69-110`) lists ITS OWN fields; `hr.employee.public` (server `hr/models/hr_employee_public.py:185-202`) lists ITS OWN fields | adding / dropping an `x_` column on `hr_employee` / `hr_contract` does not touch either view. Never allow fields on those two models |
| Delete cascades | `hr.payslip.import.mapping.target_field_id` `ondelete='cascade'` (D) | silent loss of mappings → blocker |
| Contract approval | drawer term saves go through `_cd_propose` (B.1) | editing a custom contract field in the drawer may raise an approval request where a route is published — owner should know |
| Drawer kinds | contract `toggle` assumes selection; no boolean/long text/file kinds (B.1) | FS-4 must add kinds |
| Audit | vault audit is data-driven (`biz.audit.rule`, `pb_employee_vault/data/audit_rule_data.xml`; models `hr_employee_audit.py`, `hr_contract_audit.py`) | custom fields are not on the timeline unless a rule row is added (optional) |
| Debranding | `biz_debrand/models/ir_model_fields.py` only rewrites labels at read time (`get_field_string/help/selection`) | harmless; labels containing the platform name would be scrubbed on display |
| Tenants / template | provisioning clones the golden DB: `_step_clone` → `exp_duplicate_database(template, slug)` (`pb_tenants/models/service.py:833-839`); rollouts run `-u` | a field made in `payobook_template` reaches every NEW tenant (rows + columns + data); a field made in one tenant stays in that tenant only (DB per tenant, nothing syncs it). `-u` never drops `state='manual'` fields |
| Registry across workers | create/unlink call `_setup_models__` + `init_models` (`ir_model.py:1050-1058`, unlink :980-1013, sets `registry_invalidated`) | standard signalling — FS-1 test 11 must prove it |
| Column count | hr.employee already has ~330 `ir.model.fields` rows (Mapping comment `pb_formula_studio.py:10846`) | the 60-per-model cap keeps far from Postgres' 1,600-column limit |

## Facts that most change the design
1. Server == origin/19.1 for every screen module (no hidden newer versions).
2. Side panel custom fields need only a Python `_e360_details` override (read-only); an
   editable tab follows the `pb_job_change` patch + t-inherit precedent.
3. Contract side panel: override `_cd_terms` and the write whitelist follows; but saves go
   through contract approval, and `CdEditor` is a one-cell editor, not a section renderer.
4. No pay-run "computing" flag exists — the guard must be invented (recent draft/verify
   payslip writes + DDL lock timeout).
5. Manual fields copy by default; renewal wizard does not carry them, import copy does;
   deleting a field cascades away its import mappings.
