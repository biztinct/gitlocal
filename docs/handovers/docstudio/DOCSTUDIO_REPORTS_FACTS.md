# DOCSTUDIO — verified plumbing: Explorer, saved views, schedules, Excel, Form builder catalogue, Insights hub, access (recon 2026-11-22)

Do not re-derive; re-locate by name if a line moved.

# Reconnaissance: plumbing for a self-built report builder and for filling a customer's own Excel layout

Everything below was read on branch `19.1` of `/Users/adity/Documents/GitHub/gitlocal`. Paths are relative to that folder. Copies under `.claude/worktrees/` are left out.

---

## 1. pb_explorer (Analytics Explorer)

**It covers payroll only.** It has no people, leave, attendance, hiring, assets or training data. Those live in `pb.module.insights` (section 5).

**Manifest:** `pb_explorer/__manifest__.py`
- Version `19.0.2.8.0`.
- Depends on `web, mail, om_hr_payroll, pb_hr_payroll_base, pb_payruns, pb_import_kit, pb_insights, pb_group`.
- Assets, in order: `scss/explorer.scss`, `js/pbex_icons.js`, `js/pbex_charts.js`, `js/explorer.js`, `js/explorer_palette.js`, `xml/explorer.xml`.

**Fact tables** (`pb_explorer/models/pb_fact.py`). These are derived tables, and only `pb.fact.builder` writes to them.
- `pb.fact.run` (:49) — one header per pay run.
  - Period columns: `month`, `year`, `quarter`.
  - Run details: `cycle`, `division`, `basis` (approved / provisional).
  - Freshness: `token`, `dirty`.
  - Coverage counters.
  - GROUP P3 columns: `config_id`, `currency_id`, `division_id`, `is_advance`.
- `pb.fact.line` (:138) — one row per run × department × `category_type` × component `code`.
  - Carries `amount`, `headcount`, `is_rollup`.
  - Never sum `headcount` across components; it double-counts people.
- `pb.fact.emp` (:187) — one row per run × employee × `category_type`.
  - Carries `amount`, `person_id`, `fte`, `job_id`, `charged_to`, `charged_from`, `is_split`.

**Builder** (`pb_explorer/models/pb_fact_builder.py`)
- Methods: `ensure_fresh` :322 (cap `_ENSURE_CAP=8` :46), `build_runs` :364, `cron_build` :846, `rebuild_all` :859.
- Cron `cron_pb_explorer_build`, every 30 minutes, anchored on `model_pb_fact_run`: `pb_explorer/views/pb_explorer_action.xml`.
- Pay-run write hook: `models/hr_payslip_run.py` — `write` :36, `_approval_apply` :47, `_pbx_mark_schedules_due` :53.

**How lenses, measures and dimensions are declared.** They are module-level dicts in `pb_explorer/models/pb_explorer.py`:
- `_GATE_GROUPS` :48
- `_MEASURES` :69 — 16 measures, chosen by category type: net, gross, basic, allowances, deductions, tax, social, employer_cost, statutory, total_cost, component, headcount, fte, cost_per_head (derived), charged_to, charged_from.
- `_DIMENSIONS` :121
- `_BREADCRUMB` :157
- `_GRAINS` :160
- `_CHARTS` :168 — column, stacked, line, donut, heatmap, table, compare.
- `_FILTERS` :173
- Translated words are built in functions: `_measure_words` :230, `_dimension_words` :245, `_grain_words` :257. Literals inside a dict never get translated.
- `_LENSES` :340-386 — 11 saved specs: cost, statutory, movement, benefits, perhead, yoy, mix, tax, compare, divisions, components. The comment says "nine".
- `_CLASSIC_REPORTS` :333.

**Breakdowns added by other modules at run time** (FS-8 hooks), :431-512:
- `_pbx_extra_dims`, `_pbx_extra_group`, `_pbx_extra_source`, `_pbx_extra_labels`, `_pbx_extra_options`, `_pbx_extra_gone`.
- Keys look like `prefix:…` (regex `_EXTRA_KEY` :291). Column names come from `_extra_col` :298.

**Server path**
- `query` :782 → `_clean_spec` :555 (every value must match a registry key) → `_resolve_table` :686 (line or emp; refuses a split that would double-count) → `_scope_runs` :745 (sudo, `company_id IN _co_ids()`, `ensure_fresh`) → `_query_one` :1237 or `_query_derived` :1417.
- The answer then gets `_labels`, `_trail`, `_heads` :813, `_resolve_period` :1720 and `_period_weights` :1818.
- Other entry points: `get_schema` :1917, `resolve_spec` :516, `drill` :2149, `narrate` :2674, `ask` :2939.
- Access: `_require` :398, then sudo / raw SQL. Company and division narrowing comes from `pb.group.scoped` (`_co_ids` :411, `_visible_divisions`).

**Client side** (`static/src/js/explorer.js`)
- Component `PbExplorer` :80, template `pb_explorer.PbExplorer` (explorer.xml:7).
- Registered as client action `pb_explorer_cockpit` (:2163). The action record is `pb_explorer.action_pb_explorer`.
- All server calls go through the `orm` service; there are no HTTP controllers:
  - `get_schema` :272, `query` :284, `resolve_spec` :206, `drill` :1520
  - `export_csv` :1559, `export_xlsx` :1586
  - `my_views` :1628, `open_view` :1663
  - `pb.explorer.view` `pbx_save` / `pbx_update` / `pbx_delete` :1733 / :1752 / :1815
  - `schedule_drawer` / `schedule_save` / `schedule_pause` / `schedule_delete` / `schedule_send_now` :1836-2008
  - `ask` :2083, `narrate` :2121
- Incoming context keys: `pbex_lens`, `pbex_spec`, `pb_focus`.
- Link hashes: `#pbex=` (`HASH_KEY` :78) and `#pbxv=<id>` (:641).

**Charts**
- `pbex_charts.js`: `ensureChartJs` :31 (lazy `loadBundle("web.chartjs_lib")`, no CDN), `chartConfig` :171, `donutArcs` :51, `heatmapCells` :88, `waterfallBars` :135.
- **One chart at a time:**
  - The spec holds a single `chart` key.
  - There is one `<canvas t-ref="canvas"/>` (explorer.xml ~:745). Donut and heatmap are SVG branches (~:765 / ~:803).
  - `syncChart` :1424 keeps a single `this._chart` and redraws only when a signature changes. It calls `Chart.getChart(canvas)?.destroy()` first. `destroyChart` is :1475.
  - Animation is off.
- ⌘K palette entry: `explorer_palette.js`, sequence 3350, gate `EXPLORER_GATE`.

## 2. Saved reports and saved views

| Model | File | Fields | Sharing | How it reopens |
|---|---|---|---|---|
| `pb.explorer.view` | `pb_explorer/models/pb_explorer_view.py:42` | `name`, `user_id`, `shared` (Bool), `spec` (Json), `period_preset`, `sequence`, `schedule_ids`. Caps `NAME_MAX` 80, `VIEW_CAP` 50 per owner. `SPEC_KEYS` :37, `MOVING` presets :33 | Rules in `security/pb_explorer_rules.xml`: read own or shared, write own, `base.group_system` any. ACL `base.group_user` CRUD. Every RPC also calls `_require()` | `pb.explorer.open_view` :267 → `_pbx_spec_now` :81 (resolves a moving period) → `_clean_spec`. Adds a "drift" note :99; `_pbx_lost_extra` / `_pbx_forget_extra` :113-161. `my_views` (pb_explorer.py:2657) is part of the `get_schema` answer :2087 |
| `pb.filter.view` | `pb_filter_kit/models/filter_view.py:57` | `name`, `screen`, `user_id`, `shared`, `filters` (Json), `search_text`, `sequence`, `columns` (Json) | `security/filter_view_rules.xml` (the Explorer's rules were cloned from this) | `pbf_save` :85, `pbf_update` :99, `pbf_delete` :115, `pbf_columns_read`/`save`/`reset` :145-196 |
| `pb.list.layout` | same file :214 | Company-default columns per `screen` | Administrators only | `_pbf_for` / `_pbf_set` |

- The Insights "Reports" tab stores nothing. `pb.module.insights.catalogue` (`pb_insights/models/module_insights.py:229`) returns the static `REPORTS` dict :24-56.
- `pb_form_studio_explorer/models/form_studio.py`: `_pbfx_report_views` :54 and `_pbfx_report_uses` :72 list saved Explorer views that use a Form-builder field (used for the warning before a field is deleted).

## 3. Scheduled sends, exports and Excel libraries

**Scheduled send** (`pb_explorer/models/pb_explorer_schedule.py`)
- `pb.explorer.schedule` :100
  - Fields: `view_id`, `user_id`, `company_id`, `cadence` (weekly / monthly / payrun), `weekday`, `monthday` (1–28), `recipient_ids`, `active`, `next_due`, `last_run`, `send_count`.
  - Caps: 25 recipients, 20 schedules per owner. Sends at 07:00 company time, falling back to `Asia/Ho_Chi_Minh`.
- `pb.explorer.schedule.log` :506.
- Cron `cron_pb_explorer_schedule_send`, hourly, `noupdate`: `pb_explorer/data/pb_explorer_schedule_data.xml`.
- `_cron_send_due` :284 moves `next_due` forward and commits that **before** building anything.
- `_send_one` :314 loops over recipients, each in its own savepoint.
- **The "run with the reader's access" rule** is `_pbx_mail_for` :379-457:
  - `pb.explorer.with_user(user)`.
  - `allowed_company_ids` is set explicitly to that user's own companies, default first (:390-395, ledger QF2-G1).
  - `WORDS_LANG` is set to the recipient's language (:344).
  - It queues one `mail.mail` with the xlsx attached (`auto_delete`). It never forces a send.
- Mail switched off is detected by `_pbx_mail_on` :276 (any active `ir.mail_server`). The result is logged as `email_off`, never raised as an error.
- "After each pay run": `_mark_due_after_run` :491, called from the pay-run hook.
- Other jobs that send things on a timer:
  - `pb_training` pack: `data/ir_cron.xml:52`, `models/pack.py` `_cron_pack` :102, `send_pack` :121. Switched off by default.
  - `pb_rnr/models/digest.py:56`.
  - `pb_demo_portal/models/signup_report.py`.
  - `pb.training.schedule` is course re-assignment, not reports.

**Where Excel files are built**
- `pb.explorer`: `_export_rows` :2327 (shared by CSV and Excel), `export_csv` :2399, `export_xlsx` :2449, `_xlsx_bytes` :2535 (openpyxl, one block per currency).
  - Returns `{ok, file_b64, mimetype, filename, rows, truncated}`. The browser downloads it as a Blob (explorer.js:1580-1603).
  - File names use `product_label(env)` :2384.
- `pb_filter_kit/models/filter_mixin.py`: `pbf_export_table` :683 and module-level `_xlsx_bytes` :744.
  - openpyxl; `EXPORT_CAP` 10000; formula-safe text writer `_set_text`.
- `biz_access/models/access_export.py` — `biz.access.export`: shared openpyxl helpers `_wb`, `_header`, `_widths`, `_file`. It never uses sudo.
- Other `export_xlsx` methods:
  - `pb_people_reports/models/people_reports.py:658` (xlsxwriter)
  - `pb_payrun_results/models/payrun_results.py:484` (`export_grid`)
  - `pb_hiring/models/analytics_p7.py:61`, `pb_training/models/numbers_l6.py:608`, `pb_goals/models/analytics.py:510`, `pb_fund_payments/models/fund_board.py:701`, `pb_retro/models/retro_board.py:938`

**Excel libraries in pb_* / biz_* code**
- **openpyxl**: 104 files.
- **xlsxwriter**: 15 files, all importing it inside the function. Examples: `pb_people_reports` :661, `pb_pay_delivery/models/payment_list.py:423`, `pb_form_lines/models/render_vn.py:55`, `pb_audit/wizards/audit_export.py:40`.
- **xlrd**: 1 file, `pb_hr_govt/models/report_base.py:327,344`.
- No xlwt and no pandas.
- Only `pb_form_lines/__manifest__.py:79` declares an external dependency (`xlsxwriter`). openpyxl is imported inside `try` (pb_explorer.py:2458).

**Existing "fill a workbook" precedents** (relevant to filling the customer's own layout)
- `pb_hr_govt/models/report_base.py:304` `_copy_template`: loads a template shipped in `pb_hr_govt/government/` with openpyxl or xlrd and copies values into an xlsxwriter workbook.
- `pb_payroll_templates/models/templates.py`:
  - `pb.payroll.template.layout` :59.
  - `_read` :759-772 checks for zip bombs: about 80 MB unzipped, "under 10 MB" upload.
  - The hidden `_Payobook` sheet marks a workbook as one of ours (`is_template` :775).
  - Review and confirm flow at :790 / :946.
- `pb_hiring/models/analytics_p7.py:70-75` and `pb_training/models/numbers_l6.py:618-626`: open their own export with `load_workbook` and add sheets.
- `pb_pay_delivery/models/payment_list_layout.py`: user-defined layouts with header/trailer templates; `_pb_layout_xlsx` :492, preview :604.

## 4. Form builder fields in reports, and the best field catalogue

- **Engine:** `pb.form.studio` (`pb_form_studio/models/form_studio.py:112`).
  - Methods anyone may call: `fields_for(model, purpose)` :1756, `values_for` :2012, `_pbfs_values_for` :1991.
  - Purposes: `list` (marked "Show in lists"), `formula`, `all`, `portal`.
  - Only fields the caller may read are returned (`_pbfs_can_read_field` → `_has_field_access` :492).
  - Each item: `{name, label, help, type, kind, vis, countries, options, comodel}`.
  - Host models come from `_pbfs_host_models` :243. Today they are `hr.employee` (pb_form_studio_people) and `hr.contract` (pb_form_studio_contracts).
  - Field settings live in `pb.form.field.meta` (`form_field_meta.py:17`): `vis` all / hr / admin, `list_ok`, `formula_ok`, `country_ids`, `std_labels`.
  - Standard-field renames and hiding: `_pbfs_std_rules` (`form_standard.py:549`), `_pbfs_std_label_of` :541.
- **In the Explorer:** `pb_form_studio_explorer/models/explorer.py`.
  - `_pbfx_fields` :82 builds the list from `fields_for(model,'list')` per request, as the real reader.
  - Allowed types (`ELIGIBLE` :38): selection, boolean, char, date, many2one. Numbers and money are not allowed.
  - Employee grain only; `_pbx_extra_source` :199 joins `hr_employee` or the payslip's contract.
- **In lists:** `pb.form.studio.lists` (`pb_form_studio_lists/models/list_columns.py:18`): `_pbfl_columns` :27, `_pbfl_std_columns` :45, `_pbfl_cells` :94. These plug into `pb.people` and `pb.contracts` through `_pbf_columns` / `_pbf_table_rows`.
- **Elsewhere:** `pb_form_studio_reach`.
  - Access hook `_studio_extra_fields` (`models/access.py:21`).
  - Formula sources (`formula_sources.py:44`).
  - Mapping lane (`mapping.py`), Records (`records.py:29`).
- **The catalogues compared:**

| Catalogue | Location | What it covers | Use for a report builder |
|---|---|---|---|
| `fields_for` + `_pbfs_std_rules` | above | Custom fields filtered by who is reading, with plain labels in the reader's language; standard-field renames | **The best base.** The only one that respects visibility and Country of Work |
| `_application_source_catalogue` | `pb_hr_payroll_formula/models/application_domain_sources.py:161` (+ `application_payroll_source.py:337`, reach `formula_sources.py:44`, `pb_loans`) | Curated keys with `{label, unit, model, field}`: `EMPLOYEE_FIELDS` :19, `CONTRACT_FIELDS` :39, `RELATED_FIELDS` :45, bank, `DOMAIN_SOURCES` :52 (assets, exit, probation, documents, awards, leave balances) | Good curated cross-domain list; payroll-oriented and not filtered by reader |
| Mapping catalogue `_ec_right_items` | `pb_formula_studio/models/pb_formula_studio.py:10852` (lanes `_EC_LANES` :10275, types :10220, model labels :10222, `_ec_field_item` :10779) | Now **236** fields, not 193 (MAPFIX E) | Lists fields you can write to during an import, not fields worth reporting. Labels are raw `field_description`. Read with sudo, not filtered by reader |
| Access Studio `RESOURCES` | `biz_access/models/studio_catalogue.py:37-58` | 8 models, about 5 fields each, with `sensitive` lists | Used for enforcement, not as a catalogue |
| Records `_master_fields` | `pb_records/models/master_records.py:12` | Wraps EMPLOYEE/CONTRACT_FIELDS | — |

## 5. The Insights hub, access gates and masking

**Hub module:** `pb_insights_hub`
- Action `action_pb_insights_hub`, tag `pb_insights_hub`.
- Rail item `item_insights` in `data/pb_sidebar.xml:39-47`, under `pb_sidebar.sec_insights`. Its `groups_id` is the analytics user group.
- `insights_hub.js`:
  - `PbInsightsHub` renders `HubShell` with config `key:"insights"`, `feature:"insights"`.
  - Lenses: pulse (`PbInsights`), explorer (`PbExplorer`), reports (`PbModuleInsights`, props `{area:"all", startTab:"reports"}`).
  - Gate lists: `ANALYTICS_GATE` and `PAYSLIP_RUN_GATE`.
- **Adding a tab:**
  - From another module: `registry.category("pb_insights_hub_lens")` (`INSIGHTS_LENSES`) with `{key, icon, label, Component, groups, probe?, propsFromContext?}`. Bolted-on tabs start at sequence 20.
  - Or the owning hub's registry with `under:"insights"`: `pb_people_hub_lens`, `pb_payhub_lens`, `pb_hiring_hub_lens`, `pb_talent_hub_lens`, `pb_learning_hub_lens`.
  - Template to copy: `pb_people_reports/static/src/js/people_reports.js:204-224` (lens plus ⌘K row, with `probe`).
  - Helper: `registerModuleInsight` / `INSIGHT_DESTINATIONS`.
  - Tests that constrain this: `pb_insights_hub/tests/test_insights_hub.py` — `test_the_lens_order_matches_the_mockup` :202 and `test_the_hub_ships_no_model_and_no_python_at_all` :245.
- **Tab gate mechanism**
  - `pb_hub/static/src/js/hub_gates.js`: `HUB_LENS_GATES` registry and `resolveLensAccess` (groups any-of, then an optional `probe` RPC).
  - The full lens config shape is documented in `hub_shell.js:66-110` (`groups`, `probe`, `feature`, `under`, `pinned`).
  - The hub gate is advisory only. The server facade must enforce access (rule W12).
- **The non-payroll datasets:** `pb.module.insights` (`pb_insights/models/module_insights.py:176`).
  - `MEASURES` :62-173 covers: people (hr.employee), workforce (hr.attendance, hr.leave), expenses (pb.expense.claim, pb.business.trip), hiring (pb.hiring.requisition), talent (pb.goal.set), learning (pb.training.assignment).
  - Gate per area: `_allowed` :183.
  - `_source` :262 uses sudo for workforce/talent/learning and `check_access` otherwise.
  - `explore` :368 only accepts 3, 6 or 12 months. It has no saved views and no export.
- **Masking and record rules.** There is no single "can this person see pay" service.
  - The server-wide enforcer is Access Studio, in `biz_access/models/studio_policy.py`:
    - `ir.rule._compute_domain` gets `_studio_domain` ANDed in (:241-247).
    - On `base`: `__getattribute__` / `__getitem__` → `_studio_attribute_check` :256 raises AccessError for protected fields **even under sudo**. Only uid 1 is exempt.
    - Also on `base`: `_has_field_access` :294, `_search` :318, `_read_format` :323, `export_data` :367.
    - `studio_reveal` :220 shows one masked value with a reason and an audit receipt.
    - Masked fields: `RESOURCES[...]['sensitive']` — `hr.contract.wage`, `hr.applicant.salary_expected` / `salary_proposed`, `pb.hiring.requisition.budget_cost`, `hr.employee.private_email` / `identification_id`.
  - Per-screen pay checks:
    - `pb_contracts/models/pb_contract_360.py:261` `_cd_unmask_wage` (`om_hr_payroll.group_hr_payroll_manager` or admin).
    - `pb_job_change/models/job_change.py:261` `_may_see_pay` (`PAY_GROUPS` :63).
    - `pb_hiring/models/facade_p4.py:207` `_mask_money_row`.
  - Group / company scope: `pb.group.scoped` (`pb_group/models/pb_group_visibility.py:440`) — `_visible_companies`, `_visible_divisions`, `_visible_departments`, `_visibility_note`.

## 6. Cockpit pattern to copy

**Smallest full example:** `pb_workforce_insights`
- Manifest assets: scss, js, xml.
- Action `views/pb_workforce_insights_action.xml`: `ir.actions.client`, tag `pb_workforce_insights`.
- Facade `models/pb_workforce_insights.py:63`: abstract model, `_GATE_GROUPS` :41, `_require` :69.
- JS `static/src/js/workforce_insights.js`: `PbWorkforceInsights` :22, `static props = {action, "*"}`, `orm.call(MODEL,"get_board")` :61, registered as an action at :258.
- Template `pb_workforce_insights.PbWorkforceInsights`; root `<div class="pbwi pbim">` with `pbwi--embedded` when `props.embedded`.
- SCSS root `.pbwi`, using `--pbim-*` tokens.

**Screen that is a hub tab with Excel and the filter kit icons:** `pb_people_reports`
- Lens registry entry :204, ⌘K row :215.
- `can_open` probe; `_require`; inherits `pb.group.scoped`.
- `export_xlsx` downloaded as a Blob (:178-198).

**Menus:** these screens use `pb.sidebar.item`, not `ir.ui.menu` (`pb_sidebar/models/pb_sidebar.py:27`: `action_xmlid`, `action_tag`, `groups_id`, `match_action_tags`). Reach screens by xmlid, never a bare tag, or the breadcrumb reads "Unnamed" (W98).

**pb_filter_kit**
- Server: inherit `pb.filter.mixin` (`filter_mixin.py:52`) and declare `_pbf_spec`, `_pbf_model`, `_pbf_columns`, `_pbf_table_rows`. Exposes `pbf_layout`, `pbf_counts`, `pbf_export_table`.
- Client: `useFilterKit` (`filter_kit.js:1009`) and `PbFilterLayout` (`filter_components.js:361`); table parts `PbListTable`, `PbColumnsButton`, `useListColumns`, `saveFile` (`list_table.js`).
- Small user to copy: `pb_structures/static/src/js/structures.js` (123 lines). Server-side users include `pb_assets/models/pb_assets_board.py`.

## 7. Docs

**State of the files.** `docs/handovers/wdgap/WDGAP_LEDGER.md` in the working copy is **locally modified down to 91 lines**. The version at HEAD has 439 lines, including all the gotcha rows. Read it with `git show HEAD:docs/handovers/wdgap/WDGAP_LEDGER.md`. `FORMSTUDIO_LEDGER.md` (138 lines) is not tracked in git.

**(a) Conventions every handover follows**
- White-label: the word "Odoo" never appears in anything a user sees or receives. "Payobook" never appears in generic `biz_*` modules.
- Plain screen words, Lucide icons, quiet boards, "extreme WOW, best in class".
- `vi`/`id` `.po` entries for every new string, plus a PO parse gate.
- Stay in your lane: extend other modules by `_inherit`, patch or registries, and never edit `pb_lifecycle`, `pb_pack_*` or `pb_me_portal`. FORMSTUDIO :79-86 lists more forbidden modules.
- Version bump on every module whose Python/XML/data changes.
- Silent install: empty boards, quiet crons.
- Mail is switched off on purpose on rize, sudima and p0clone, and must not cause errors.
- Git:
  - Your own worktree, branch cut from `origin/19.1`.
  - Explicit-path commits; no stash, no force-push.
  - Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Never commit `outputs/`, `SUDIMA/` or `RIZE/`.
- One local test database at a time, dropped afterwards.
- Bounded polls; on a usage-limit error, commit work in progress and mark the report PAUSED.
- Builders do not deploy.

Sources: WDGAP_LEDGER :34-68, WDGAP_WAVE_RULES.md :15-59, FORMSTUDIO :71-102.

**(b) Deploy and verify ritual**
- Tiers: looks-only / normal / risky. Risky means backups, then a rehearsal on a copy with jobs and mail off.
- One addons directory; per-module scoped `rsync --delete`.
- Hash-compare each module on both sides, and check `latest_version` in all five databases (never abm).
- START and DONE lines in `/opt/deploy-notes.md`.
- Cron snapshot before and after.
- Asset purge plus a `web.assets.version` bump.
- Warm each site with curl, then a browser walk with a clean console.
- Sources: WDGAP_LEDGER :70-86 and `CLAUDE.md` :5-58.
- `FS16_HANDOVER.md` :82-104 is the fullest written version. It adds: the lock file, HOLD lines, 15 minutes with no signed-in activity, rehearsal with the live module set, and opening every changed page before and after go-live.

**(c) Handover structure, and the precedent to use**
- Use **`docs/handovers/wdgap/WDGAP_QF2_HANDOVER.md`**, together with `WDGAP_QF2_FACTS.md`. It covers the same ground: Explorer saved views, Excel and scheduled email.
- Its sections:
  - "Read first" plus the line about being implementer and tester
  - §1 Scope (A/B/C items with file:line)
  - §2 Binding non-goals
  - §3 Safety rails R1..R10
  - §4 Architecture — exact seams
  - §5 Numbered test cases
  - §6 Working rules
  - §7 Report back
- The newer FS-family layout (FS16) is shorter: Facts / Scope / Tests / Deploy / Report.
- What a report must contain: WAVE_RULES :61-67, FORMSTUDIO :99-102.

---

## Gotchas noticed

1. The Explorer and the non-payroll Insights measures are two separate engines. `pb.module.insights` has fixed measures, only 3, 6 or 12 months, and no saved views or export.
2. `pb_explorer.py` must never write. `test_fact_engine.py:322` (`test_08_facade_never_writes`) checks this. Put write code in separate files, as `pb_explorer_view.py` and `pb_explorer_schedule.py` do.
3. The Explorer reads through raw SQL with sudo, so Access Studio field rules and record rules do not apply there. The only fences are `_require`, `_co_ids` and `_visible_*`. ORM reads with sudo of fields in `RESOURCES` still **raise** AccessError (they are not masked) for anyone but uid 1.
4. `with_context(dict)` carries `allowed_company_ids` over from the old context (QF2-G1). `_()` in a cron has no language (QF2-G2). The "skip commit in tests" check must use `odoo.modules.module.current_test` (QF2-G3; `_testing` :66).
5. `pb_insights_hub` must stay with no Python and a fixed lens order. Add tabs only through registries.
6. The Explorer's `_xlsx_bytes` writes labels as plain values, with no formula-injection guard. The filter kit's `_set_text` has one, so use that when filling templates.
7. Caps that limit a builder: `_MAX_SERIES` 24 (the Excel file holds only the top 24 rows and reports the rest as truncated), `_EXPORT_CAP` 20000, `_RUN_SCAN` 200 runs, `_ENSURE_CAP` 8 runs built per request; anything not built yet is reported as pending.
8. `hr.payslip.run` has no `company_id` on this build. Scope through payslips (`pb_explorer.py:763`; ledger S5M-3).
9. FACTS file:line references drift. For example, FS8_FACTS cites `fields_for` at :1597 but it is now at :1756.
10. The docstring at `pb_explorer_view.py:13` names `pb_explorer_view_rules.xml`. The real file is `security/pb_explorer_rules.xml`.
11. Never name a JS parameter `s` in `explorer.js` (QF2-G4). A doubled hyphen inside an XML comment breaks the whole template file (W22/W72). Sass `min()`/`max()` with mixed units breaks the whole backend bundle (S9C-2).
12. Bump the version on every asset change. Locally, purge the assets **and** restart the server (QF2-G6, QF3-7).
13. "HR only" via `hr.group_hr_user` also includes every payroll officer (S9B-2).
14. The comment in `hub_gates.js` :30 says a group that will not resolve "fails OPEN", but the code at :39-43 sets it to false on an exception.
