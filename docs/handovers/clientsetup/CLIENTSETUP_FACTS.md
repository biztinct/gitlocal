# CLIENTSETUP — verified plumbing facts (do not re-derive)

Collected read-only on 13 December 2026 against `origin/19.1` at `7819cdddf`. Paths are relative
to the repo root. Line numbers were correct at that commit: re-check a line before you lean on it,
but do not re-discover the architecture.

## 1. The guided shell — `pb_guided_studio`

- Manifest `pb_guided_studio/__manifest__.py:6`; depends on `web`, `pb_import_kit`, `pb_hub`;
  `web.assets_backend` only.
- Component `GuidedStudio` `static/src/js/guided_studio.js:234`, template
  `pb_guided_studio.Studio` `static/src/xml/guided_studio.xml:3`. Props `:236-244`: `studio`,
  `crumbs`, `chip`, `readonly`, `loading`, `rootClass`, `groups`, `filter`, `footer`, `top`;
  index mode: `index`, `progress`, `eyebrow`, `dotIcons`; first-time: `meter`, `fold`.
- Hook `useGuidedStudio(options)` `guided_studio.js:31`: `steps`, `status(key)→{state,text}`,
  `locked`, `canGo`, `initialStep`, `onSelect`, `onLeaveStep`, `primary`, `backXmlid`,
  `beforeLeave`, `dirty`, `inactive`. Step = `{key, group, title, heading, lead, lockHint, icon?,
  n?}`. Rail line = `status.text` (`guided_studio.xml:34`).
- Slots: `back`, `crumb`, `top-extra`, `rail-top`, `rail-empty`, default, `primary`,
  `footer-extra`, `facts`, `example` (`xml:54`), `overlay`, `state`, `skeleton`.
- Parts `static/src/js/parts.js`: `GsChoiceTiles:8`, `GsSwitchRow:14`, `GsBigNumber:19`,
  `GsChecklist:23`, `GsExample:28`, `GsYearStrip:33`, `GsSplitBar:40`, `GsDone:48`, `GsRing:56`,
  `GsField:69`, `GsRowPanel:157`. `GsListEditor` `static/src/js/list_editor.js:56`. Icons:
  `gsIcon` in `icons.js`.
- Tokens `static/src/scss/guided_studio.scss:2-25` under `.pbim.pbgs` (`--pbgs-*` on `--pbim-*`;
  primary `#5A4BB0`, ok `#2E7D4F`, radius 14px, display font Manrope). Grid
  `236px minmax(0,1fr) 328px` at `:88`; narrow breakpoints `:447-466`.
- Clone this precedent: Leave policy studio — `pb_leave_setup/static/src/js/policy_studio.js`
  (imports `:7-9`, hook `:47-49`, status `:325-339`, registry `:537`), steps
  `policy_words.js:24-40`, template `policy_studio.xml:20` (facts `:128`, example `:132`), action
  `pb_leave_setup/views/leave_setup_actions.xml:26-28`.
- Standard: `docs/design/GUIDED_STUDIO_STANDARD.md`; score its section-10 checklist in each
  report.

## 2. Settings — `pb_settings`

- Mode switch template `pb_settings.SettingsStudio.modes`
  `static/src/xml/settings_studio.xml:218-225`, used at `:17` (main top bar) and `:29` (menu
  rail), shown when `canSwitch`. JS `static/src/js/settings_studio.js`: `state.mode` `:325-331`,
  `loadProgress` → `pb.settings.setup_progress` `:449-470`, `firstSteps()` `:474`, `applyMode`
  `:500`, `setMode` `:520`. Choice remembered in `sessionStorage` `pbst.mode.<page>`.
- Live flag = system parameters: `pb_settings.live`, `pb_settings.live.<menu>`,
  `pb_settings.confirmed.<ref>` (`models/setup_progress.py:50-53`, read `:193-206`). Set by
  `go_live` `:355-370` (also moves administrators' first screen to Home `:372-385`).
  `_mark_existing_live` `:414` (post-migrate `migrations/19.0.1.13.0/post-migrate.py:18`).
  New tenants: `pb_tenants/models/service.py:1078` makes Settings the first screen.
- Needed-first steps: `NEEDED` `setup_progress.py:57-65`; done tests `_RULES` `:88` + `_done_*`.
- `settings_homes.js`: `MENU_HOMES:36` (which menu owns which card), `MENU_DOORS:56`,
  `RETIRED:71`. `workspace_settings.js`: `workspaceSections ~:10-30`, `WorkspaceSettings:179`,
  `HubShell` patch `:230-262` (adds the pinned Settings lens per hub — there is no menu XML).
  `settings_inplace.js`: `INPLACE:91`, `LISTS:563`, `SettingsInPlace:1050`.
- Live facts: `pb.settings.step_facts(refs, hubs, menus, sections)` `models/step_facts.py:64`,
  providers `_PROVIDERS:606`, reader's own rights, one savepoint per provider; called at
  `settings_studio.js:402`. `pb.settings` is an AbstractModel (`models/pb_settings.py:82-83`).
- Main Settings action `pb_settings_hub` (`views/pb_settings_action.xml:9-11`, registered
  `settings_hub.js:1062`).

## 3. Doors without menus

- Joining portal (public, token + one-time code): `pb_joining/controllers/joining.py` (routes
  `:172-359`, `auth='public'`), model `pb.joining` `models/joining.py:19`, codes
  `models/codes.py` (`_issue:31`, `_verify:69`, lock after 5 tries `:84-86`), rate limits
  `joining.py:26,66-80`, layout `views/joining_pages.xml:11-13` (frontend layout, no header or
  footer), sudo narrowing `joining.py:74`. A precedent for a later public link; not used now.
- `pb_sidebar` has no per-user or per-group off switch: `state.visible` depends on the current
  app/action (`pb_sidebar.js:90-93`, `~:205-240`); groups filter items only
  (`models/pb_sidebar.py:45`, `_state_for:93`).
- The fence to clone: `pb_me_portal/models/ess_landing.py` — `_pb_employee_only:66`,
  `_pb_portal_only:105`; controller redirect `controllers/ess_landing.py:44-66`.
- Names already taken: `pb_onboarding` (new-joiner experience), `pb_blueprint` (guided payroll
  set-up), `pb_tenants`, `pb_tenancy`, `pb_workforce_setup`, `pb_leave_setup`,
  `pb_import_wizard`, `pb_payrun_wizard`. `pb_client_setup` is free.

## 4. Where answers land (adapter targets) — call these, never raw `create`

4.1 **Shifts, weeks, holidays.** `hr.shift.template` (`pb_hr_workforce/models/shift_template.py:8`:
name, code, start_hour, end_hour, break_duration, is_overnight). `pb.shift.pattern` (+ `.slot`,
`.team`, `.member`; `pb_shift_patterns/models/shift_pattern.py:47,142,162,179`). Holidays:
`resource.calendar.leaves` + `pb_holiday_kind`. Facade `pb.workforce.setup`
(`pb_workforce_setup/models/setup.py:50`): `save_shift:333` (takes "HH:MM" + break minutes),
`save_week:479`, `assign_week` (`people.py:364`), `add_day_off` / `add_suggested` /
`confirm_holidays` (`holidays.py:298/391/425`), `go_live_start` / `go_live_finish`
(`golive.py:587/731`). Screen: `pb_workforce_setup/views/setup_action.xml:5`.

4.2 **Late, overtime, grace.** `pb.attendance.policy` (`pb_attendance_policy/models/policy.py:26`)
with bands `pb.attendance.policy.band` (category worker/manager, minimum, maximum, open_ended,
hours, pay_late_minutes `:105-118`) and per-shift lines `:129-140`. Person scope:
`hr.employee.pb_attendance_category`, `pb_attendance_policy_id` `:170-171`. Overtime rates
`hr.overtime.config` (`pb_hr_workforce/models/overtime_config.py:8`). Grace
`pb.attendance.rule` (`pb_attendance_flow/models/attendance_rule.py:35`). Facade:
`save_rules` → `confirm_rules` (+ `change_rules`, `discard_rules`)
`pb_workforce_setup/models/rules.py:504/644/625`; `set_late_rule` `people.py:726`.

4.3 **Approvals.** Route `biz.approval.workflow` + `.version`
(`biz_approval_workflow/models/workflow.py:17,86`); steps are JSON in the version's `definition`
(`definition.py:58-98`): `who.mode` role / manager / skip / people / team / preparer
(`:31,:116-142`), `condition` (`:36,:207`), `min_amount` + `tiers` (`:94,:153`). Holders and
backups `biz.approval.responsibility`; stand-ins `biz.approval.delegation`; which route where
`biz.approval.binding`. Request kinds `biz.approval.process` seeded in
`pb_approval_config/data/processes*.xml` and per-module files (expense, hiring offer, letters,
loans). Facade `pb.approval.matrix` (`pb_approval_config/models/matrix_facade.py:145`):
`create_workflow:349`, `save_draft:620`, `publish:794`, `set_responsibility:956`,
`set_delegation:1148`, `set_scheme_binding:1510`. Screen `action_pb_approval_matrix`
(`pb_approval_config/views/actions.xml:19`).

4.4 **Time off.** `hr.leave.type` + `pb_ls_*` fields (`pb_leave_setup/models/leave_type.py:24-50`),
service steps `pb.leave.service.step` `:101-109`, `pb_carry_cap_days`
(`pb_timeoff/models/leave_rules.py:76`), policy edition `pb.leave.policy.edition`
(`pb_timeoff/models/rize_policy.py:88-118`, publish `:268`). Facade `pb.leave.setup.save_kind` /
`starter_apply` (`leave_setup.py:756/954`).

4.5 **Payroll.** Scheme `hr.formula.config`; pay items `hr.formula.rule`
(`pb_hr_payroll_formula/models/formula_rule.py:44`). Add an allowance:
`pb.formula.studio.add_component` (`pb_formula_studio/models/pb_formula_studio.py:13419`) or
`bp_component_save` (`pb_blueprint/models/blueprint_components.py:849`). Pay day:
`bp_calendar_save` (`pb_blueprint/models/blueprint_calendar.py:300`; rules in `payday.py`);
month calendar `pb.payroll.calendar` (`pb_comp_ben/models/payroll_calendar.py:37`). Payslip
layout: `save_payslip_document` (`pb_formula_studio/models/payslip_document_studio.py:206`).
Bank file: `pb.bank.layout.studio.save_layout` (`pb_pay_delivery/models/bank_layout_studio.py:143`).

4.6 **Claims.** Kinds = `product.product` with `can_be_expensed`. Limits `pb.expense.allowance`
(`pb_expense_allowance/models/allowance.py:23-44`), `res.company.pb_expense_allow_over`. Per-diem
`pb.trip.policy` (`pb_business_trip/models/pb_trip_policy.py:13-31`). Pay-back
`pb.expense.pay.setup`.

4.7 **Company, branding, platform.** `pb.company.profile.save`
(`pb_settings/models/pb_company_profile.py:329`; accepted fields `:96-110`). Branding via
`pb_save_section('branding')` (`pb_settings/models/native_sections.py:16,26`). Email sender
`pb.company.mail.settings`. Tenant (apex database only): `pb.tenant`, `pb.tenant.domain`,
`pb.tenants.provision_start` / `tenant_set_brand` / `domain_add`
(`pb_tenants/models/service.py:740/2643/2919`) — do not call across databases (PROGRAM A1).

4.8 **People.** Jobs `hr.job` + `pb.job.level`; `pb.org.structure.save_job` / `save_level`
(`pb_org_structure/models/org_board.py:252/288`; `save_job` edits existing jobs only). Access:
`pb.access.grant` (`biz_access/models/pb_access_facade.py:254`; raises an approval request when a
roles route is live). Journey checklists `pb.journey.template` (+ `.step`). Letters:
`pb.doc.studio.create_blank` / `save` (`pb_doc_studio/models/doc_studio.py:1311/1044`).

4.9 **Changes that need approval.** `biz.approval.proposal.mixin`
(`biz_approval_workflow/models/proposal.py:86`): `route_mode:194`, `propose():256`,
`_approval_apply` → `_apply_<kind>` `:576-611`. Example: `pb.bands.proposal`
(`pb_pay/models/bands_approval.py:43`).

## 5. Gaps found — these are `todo` lines, not adapters

G1 ~~No overtime rounding / block-size field or logic anywhere.~~ WRONG — corrected by Codex in ledger CS12: full-block overtime exists in the dated Workforce rules and is applied in `pb_attendance_policy/work_rules_engine.py`. The owner approved proposals for the existing setting (CS14). Use `pb.work.rules.save_settings(company_id, revision, payload, activate=False)` in `pb_attendance_policy/models/work_rules.py` and retain administrator review and the existing activation checks.
G2 No company "languages" setting.
G3 Receipt rules are hard-coded in `check_receipt` (`pb_me_expense/models/me_expense.py:192`):
no setting for "receipt needed above an amount".
G4 No method creates an `hr.department` in `pb_org_structure` / `pb_orgchart`.
G5 No generic "source of a setting value" model. Nearest: `biz.audit.entry` (who changed what),
`hr.leave.type.pb_ls_sources`, a few `*_source` fields on `hr.formula.rule`. PROGRAM A7 adds one.
G6 No in-product practice copy of Settings (PROGRAM A2). `pb_learn` practice screens are
front-end replicas; `ops/claude_clone.sh` is a server test copy for Claude, not a product feature.

## 6. AI

- Provider config `payroll.ai.config`
  (`pb_payroll_ai_insights/models/payroll_ai_config.py`): `provider_type:18`, `purpose:28`,
  `get_active_config():100`, `get_config_for_purpose:126`, `get_provider():214`. Never send or log
  a key.
- Providers follow `BaseAIProvider` (`ai_providers/base_provider.py`): `generate_chat`,
  `generate_structured:54`, `generate_tools:79`, `generate_vision:106`, `_parse_json_response:145`.
  Anthropic accepts PDFs natively (`anthropic_provider.py:66,136`).
- Clone the Huddle wrapper `pb.huddle.ai` (`pb_huddle/models/ai.py:72`): `_config:75` (own
  purpose, then active), `_gate:97`, `_usage:108`, `_call_tools:132`, `_call_chat:150`,
  `_call_doc:168`; budgets `pb_huddle/consts.py:11`; purpose added at `capture.py:96`.
- File to text: `pb_huddle/models/doc_reader.py` — `read_places:54` (PDF pages, Word by heading,
  Excel via openpyxl `:41`, limits 40 pages / 8 sheets × 200 rows, 120,000 characters `:7`),
  `photo_image:88`.
- Quotes and validation: `pb.huddle.doc` / `pb.huddle.find` (`doc.py:11,42`),
  `checked_quote` (`doc_validation.py:115`), `parse_reply:130`, `validated_rows:175`,
  `_read_doc` (`doc_api.py:242`), clash check `_check_clashes:356`.
- Redaction: `pb_payroll_ai_insights/models/ai_redaction.py` (`redact_text`, `restore_names`).
- Usage is logged in characters and calls per day; there is no money or token tracking.

## 7. Excel, editor, uploads

- openpyxl for writing and reading. No download routes: an ORM method returns
  `{file_b64, filename, mimetype}` and the screen calls `saveFile(res)`
  (`pb_updates/static/src/js/updates_desk.js:80`). Precedent sheet with a "How to fill in" tab:
  `pb.records.desk.export_records` (`pb_records/models/pb_records_io.py:262`); read-back
  `_io_read_xlsx:424`, `import_probe:771`, `_import_columns:901`.
- Rich text: no screen uses the stock editor. House pattern = `DocEditor`
  (`pb_doc_studio/static/src/js/doc_editor.js:50`) + `DocToolbar:751`, contenteditable with
  server-side HTML cleaning.
- Uploads: FileReader → base64 → ORM `add_file` creating `ir.attachment` with a 10 MB limit
  (`pb_conduct/static/src/js/conduct_board.js:325,337`; `pb_conduct/models/pb_conduct.py:584-596`).

## 8. Module, tests, release

- Skeleton precedent: `pb_conduct` (action `action_pb_conduct_board`, tag `pb_conduct_board`,
  `views/conduct_views.xml:6`, registry `conduct_board.js:454`, version `19.0.1.1.0`). Menu
  entries are `pb.sidebar.item` records, not `menuitem` (see `pb_huddle/data/sidebar.xml`).
- Tests: `/Users/adity/odoo19/runtests.sh <module> [db]` or
  `odoo-bin -c <conf> -d <db> -u <modules> --test-enable --test-tags /<module> --stop-after-init`.
  `--test-tags /mod` runs nothing unless the module is also in `-u`.
- Release: `tools/release.sh <looks|normal|risky> <sync,csv> [upgrade,csv]` (`+name` installs).
  It refuses a commit that is not on `origin/19.1`. Rows in `docs/deploy/PENDING.md` (columns:
  Change · State and remaining checks · Commit or draft · Modules and targets · Last update or
  approval). Window: Monday–Friday 1:00 am–1:00 pm and weekends, Australia/Sydney; one combined
  release per window (`AGENTS.md:33-42`). Databases: payobook, payobook_template, p0clone, rize,
  sudima. Never `abm`.
- Translations: EN + `vi_VN` + `id_ID`; every `.po` entry needs `#. module:`,
  `#. odoo-python` or `#. odoo-javascript`, and `#: code:addons/<module>/<path>:0`. `vi_VN.po`
  must never shrink.
- Bump the version of every module you change. Push to `origin/19.1`; never force-push.
