# SETTINGSFLOW — inventory of the remaining Settings steps (read-only, 2026-12-07)

Produced by a read-only Explore agent for the architect; line numbers are as of commit 765914afa — re-check before editing.
All five live DBs have pb_workforce_setup installed, so the Attendance calculation category (marked *) is hidden everywhere.

I found 62 steps outside the excluded set. They are listed page by page below. On the main Settings page each step is a category and can have several Open buttons. On a menu's Settings page each step is one card.

**How the catalogue is built.** The main Settings page is built from `CATEGORIES` (`pb_settings/static/src/js/settings_hub.js:142-261`) plus everything added to the `pb_settings_category` registry. Two kinds of card are dropped:
- **Retired cards** (`settings_homes.js:71`): `structures`, `payroll`, `approvals/inbox`, `voice/voice_actions`.
- **Cards a menu owns** (`menuOwner`, `settings_homes.js:83`, used at `settings_hub.js:832`), as long as that menu is installed.

Menu pages are built from `MENU_HOMES` (`settings_homes.js:36-48`), the shortcuts at `workspace_settings.js:67-90`, and a lens card for Calendar and Insights (`:112, :128-132`). A step is "inline" if it appears in `INLINE` (`settings_inline.js:36-45`).

**Columns.** "Rec#" is the number of records a company would have. A number marked "seeded" comes from the module's data files; anything else is a guess. "Co." describes company scoping: `'|'` means the record rule allows `company_id = False` or one of the user's companies; `in` means the company must be one of the user's own. "Write" lists the groups that can write. For act_window models it comes from `ir.model.access`; for client actions it is the card's gate, because the server checks writes itself.

## Main Settings (shown only while no menu owns the card)

| Step (title) | Ref | Opens today | Details | Class | Write |
|---|---|---|---|---|---|
| Formula Engine | `formula` | tag `pb_formula_studio` → `pb_formula_studio/static/src/js/formula_studio.js:6490` | 6490 lines, multi-panel grid studio | BUILDER: the whole calculation studio | formula manager or user (`settings_hub.js:123`) |
| Integrations (2 buttons) | `integrations` | ① `pb_integrations` → `pb_integrations/static/src/js/integrations.js:615`; ② `pb_mapping_studio` → `pb_formula_studio/static/src/js/mapping/mapping_studio.js:2352` | 615 lines, connector ledger + drawer; 2352 lines, mapping journey | BUILDER: both are cockpits | formula admin or user (`:126`) |
| Companies & Tenants (2 buttons, platform only) | `org` | ① act_window `base.action_res_company_form` (res.company, core views, not in this repo); ② `pb_tenants` → `pb_tenants/static/src/js/tenants.js:2702` | ① 1–few companies, view fields unknown; ② 2702 lines, fleet console | ① LIST, platform only; ② BUILDER | `base.group_system`, refused on the server (`settings_hub.js:349-357`) |
| Navigation | `nav` (biz_access replaces it) | `pb_access_board` with `pb_lens:"screens"` (`biz_access/static/src/js/access_palette.js:~104-129`) → `access_board.js:2541` | 2541 lines | BUILDER: the rail is drawn as the menu | `biz_access.group_access_manager`, system (`access_palette.js:57`) |
| Access & delegation | `access` | `pb_access_board` (`access_palette.js:78-93`) | same file | BUILDER | gate `base.group_user`; the server decides writes |
| Guided setup | `guided_setup` | `pb_blueprint` (`pb_blueprint/static/src/js/blueprint_doors.js:38`) → `blueprint.js:1457` | 1457 lines, 6-step creation wizard | BUILDER: a wizard that creates a new config | formula manager or user |
| Approvals | `approvals` | client action `pb_approval_config.action_pb_approval_matrix` (`views/actions.xml:19`), tag `pb_approval_matrix` → `matrix_room.js:654` | 654 lines plus ApprovalBuilder, People and History tabs | BUILDER | `APPROVAL_CONFIG_GATE` (`palette.js:35-40`) |
| About Payobook (2–3 buttons) | `about` | `pb_tenancy_whats_new` (`whats_new.js:124`), `pb_tenancy_plan_usage` (`plan_usage.js:157`), `pb_tenancy_support` (`support_page.js:202`) | 124, 157 and 202 lines | What's new and Plan are read-only (no setting). Support access is CHOICE (one allow switch plus a log) | none; Support card needs `biz_access.group_access_manager` (`tenancy_settings.js:32,107`) |
| Vendors | `vendors` | `pb_vendors_board` → `vendors_board.js:607` | 607 lines, board + drawer | BUILDER | `VENDOR_GATE` (`vendor_palette.js:50`) |
| Workflow Studio | `workflow_studio` | client action `pb_lifecycle.action_pb_workflow_studio` (`workflow_action.xml:3`) → `workflow_studio.js:13-51`, an **iframe** of `/pb_lifecycle/static/workflow/` (~4281 lines) | 128-line wrapper | BUILDER (iframe app) | `pb_lifecycle.group_workflow_designer`, system |
| Form builder (2 buttons) | `form_builder` | `pb_form_library` → `field_library.js:478`; `pb_page_builder` → `page_builder.js:675` (card added at `pb_form_studio_portal/.../settings_card.js:11`) | 478 lines, list + side-sheet editor; 675 lines, 3-panel studio | BUILDER for both: fields carry many properties, and the page builder is a studio | `base.group_system` |
| Group (2 buttons) | `group` | ① client `pb_group.action_pb_group` (`pb_group_action.xml:20`) → `group_room.js:1003`; ② act_window `action_pb_exchange_rates` (`:32`): res.currency.rate, list,form, core views (columns unknown) | ① 1003 lines; ② many dated rates, company-scoped in core | ① BUILDER; ② LIST | `GROUP_GATE` (`group_palette.js:41`) |
| AI providers (2 buttons) | `payai_providers` | `payai_settings_insights` / `payai_settings_doc_ocr`. These are **function actions that open a Dialog** (`provider_settings.js:62-66`) | 72-line file; rows of connections with enable/pause/test | LIST | system, `group_payai_admin` |
| Original application settings | `native_apps` | rows that open native settings menus (`settings_hub.xml:47-58`) | — | not a single setting; leave as links | platform only |

## Home › Settings

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Templates | `announcements/comm_templates` | act_window `pb_hr_comm.action_pb_hr_comm_template` (`comm_views.xml:297`), pb.hr.comm.template, list,form | list: sequence, name, subject, company_id, note. Form adds active, `body_html`, `poster_ids`, and an "action_use_it" button. 0 seeded, ~5–15. Co.: `'|'` (`pb_hr_comm_rules.xml:112`) | LIST, but the HTML body and posters need a row drawer | comm user (create/write), comm manager/admin (all) (csv 7-9) |
| Who looks after them | `announcements/comm_responsibles` | `action_pb_hr_comm_default` (`:324`), list only, editable | company_id, user_id, note. ≤1 per company, 0 seeded. Co.: `in` (`rules.xml:119`) | LIST | comm manager, comm admin (csv 16-17) |

## Calendar › Settings

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Personal connections | `connections` (lens) | `props.select("connections")`, which switches the same HubShell to `SharedCalendar {connectionsOnly}` (`shared_calendar.js:288`; template `shared_calendar.xml:69-70`) | connect your own Google or Microsoft account | CHOICE | the user themself |
| Calendar providers | `calendars/calendars` | `pb_calendar_admin` → CalendarAdmin (`shared_calendar.js:292-330`; file is 359 lines) | 2 provider blocks: client_id, client_secret, paused | CHOICE | gate `base.group_system`; server check unknown |

## Payroll › Settings

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Bank layouts | `bank_layouts/bank_layouts` | client `pb_pay_delivery.action_pb_bank_layouts` (`bank_layout_views.xml:6`), tag `pb_bank_layouts` → `bank_layouts.js:279` | 279 lines: shipped layouts are read-only; own copies have a column editor and a demo preview | BUILDER (small) | payroll manager, system (`bank_layouts_doors.js:17`); the server decides |
| Insurance & Tax | `statutory/statutory` | `pb_statutory` → `statutory.js:339` | cockpit with KPIs, rates, brackets and data tabs. Read-only (`statutory.js:27-28`); edits happen in native forms | BUILDER | payroll base user or manager (gate); writes unknown |

## People › Settings

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Pay scales | `pb_pay_scales.action_pb_pay_scales` | client (`pb_pay_scales/views/actions.xml:4`), tag `pb_pay` with `pb_tab:'scales'` → PbPayScreen `pay_hub.js:1779` plus the `scales` tab (`pb_pay_scales/.../scales_tab.js:685`; module JS is 1254 lines) | multi-tab pay screen | BUILDER | `pb_pay.group_pay_manager` (+system) |
| Pay bands | `pb_pay.action_pb_pay_band` | act_window (`pb_pay_action.xml:49`), pb.pay.band, list,form | list: family_id, level, country_code, min/mid/max_amount, date_from, date_to, people_count (read-only). Form adds currency_id, `company_ids`, job_ids, note. Count unknown (~families × levels). Scoped by `company_ids` many2many (empty = all); no record rule found | LIST | pay manager (no delete), system (csv 6-7) |
| Documents | `documents/doc_studio` | `pb_doc_studio` → `doc_studio.js:1084` | 1084 lines: editor, toolbar, rule builder | BUILDER | lifecycle admin, system (`settings_card.js:14`) |
| Journey checklists | `pb_lifecycle.action_journey_template` | act_window (`journey_template_views.xml:109`), pb.journey.template, list,form | list: sequence, name, case_type, country_id, step_count, company_id, active. Form: nested `step_ids` (name, step_kind, assignee_rule/user, anchor, offset_days, escalation_days, blocking_ff, mail/letter template, description, form_questions_json), note. 6 seeded. Co.: `'|'` (`pb_lifecycle_security.xml:69`) | LIST + a nested step list (borderline BUILDER) | lifecycle admin, system |
| Journeys | `journeys/journeys` | `pb_journeys` → `journeys.js:543` | board of journeys in progress; not configuration | BUILDER; already supports `embedded` | `LIFECYCLE_GATE` (`lifecycle_hub.js:34`) |

## Hiring › Settings

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Hiring set-up | `hiring/hiring_setup` | client (`recruit_p1.xml:39`), tag `pb_hiring_setup` → **a whole Hiring HubShell** opened on its `setup` lens (`hiring_hub.js:139-146`) → `PbHiringSetup` (`hiring_setup.js`, 431 lines, patched by hiring_f2/p5/p6/p7/p8) | six cards: stages (drag to reorder), presets, retention… | BUILDER (already a lens component, `hiring_hub.js:103-108`) | hiring manager/admin, system; the server checks `pb.hiring._require_write` |
| Application forms | `hiring/hiring_forms` | `pb_hiring_forms` → `hiring_forms.js:703` | per-role forms in 3 languages | BUILDER | same |
| Countries | `hiring/hiring_rules` | client (`rfit_f2.xml:6`), tag `pb_hiring_setup` with `pb_setup_focus:'countries'` → the same PbHiringSetup | the countries card | BUILDER section; can mount `PbHiringSetup setupFocus="countries"` | same |
| What a panel scores on | `hiring/hiring_criteria` | act_window pb.hiring.criterion. `premium_views.xml:391` overrides it to kanban,form (`js_class pb_hire_cards`); it loads after `interview_views.xml` (manifest lines 251, 276) | name, help_text, sequence, company_id, active. 5 seeded (`data/hiring_criteria.xml`). Co.: `'|'` | LIST | hiring admin, system (csv 49-50) |
| What a background check covers | `hiring/hiring_bgv_lines` | pb.hiring.bgv.template, kanban,form (`premium_views.xml:456`) | name, help_text, sequence, company_id, required, active. 6 seeded. Co.: `'|'` | LIST | csv 59-60 |
| What a joiner is asked for | `hiring/hiring_doc_lines` | pb.hiring.doc.template, kanban,form (`premium_views.xml:521`) | same fields. 6 seeded. Co.: `'|'` | LIST | csv 72-73 |

## Workforce › Settings (mission lens, `pb_workforce_workspace/static/src/workspace.js:31`)

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Set up Workforce | `workforce_workspace/setup` | With pb_workforce_setup installed: `pb_workforce_setup_studio` → SetupStudio (`setup_studio.js:519`; module JS 4566 lines), registered with force at `takeover.js:59-65`. Without it: client `action_workspace_setup` → WorkforcePanel (`workspace.js:86, 213-219`) | 7-step guided studio | BUILDER | hr_attendance officer (gate); server unknown |
| Attendance connectors | `attendance_connectors/attendance_connectors` | Opens the studio's `clocks` step when the studio is installed (`workspace_settings.js:221-223`). Otherwise act_window `pb_clock.action_clock_connectors`: pb.clock.connector, list,form | name, company_id, source_type, source_group, tz, history_from, interval_minutes, code_field, publish_punches, plus pair/download/enable/revoke buttons. 1–few per company (guess). Co.: `in` | BUILDER (studio step), or LIST + setup actions | hr_attendance manager (create/write, no delete; csv 13) |
| Calculation policies* | `attendance_calculation/policies` | pb.attendance.policy, list,form (`policy.xml:17`) | list: name, company_id, tz, state. Form: many fields, nested shift_ids and band_ids, activate/retire. Co.: `in` | BUILDER-ish form | attendance manager |
| Employee attendance settings* | `…/employees` | hr.employee, `employee_list` view, editable | only `pb_attendance_category` and `pb_attendance_policy_id` are editable; one row per employee | LIST | unknown (hr.employee ACL) |
| Review rosters and hours* | `…/rosters` | hr.shift.planning (`shift_planning_views.xml:160`), list,calendar,form,pivot | operational, hundreds of rows or more | not configuration; leave as a link | — |
| Recurring shift patterns* | `…/patterns` | `pb_shift_patterns` → `patterns_board.js:624` | already a mission lens (`patterns_palette.js:45`), supports `embedded` | BUILDER | server `can_edit` |
| Normal working calendars* | `…/calendars` | `resource.action_resource_calendar_form` (`resource_calendar_views.xml:190`) | name, hours_per_week, work_time_rate, schedule_type, full_time_required_hours, company_id. A few per company | LIST (attendance lines on the form) | core |

\* The Attendance calculation category is removed when pb_workforce_setup is installed (`takeover.js:70-72`). On the main page these xmlids are redirected to studio steps (`takeover.js:42-48`).

## Expenses › Settings

| Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Per-diem policies | `pb_business_trip.action_pb_trip_policy` | list only, editable (`pb_trip_policy_views.xml:3-24`) | name, country_id, city_tier, per_diem_rate, currency_id, per_diem_channel, company_id, sequence. 2 seeded. Has company_id; no record rule found | LIST | `hr.group_hr_manager` |
| Trip expense categories | `…action_pb_trip_expense_category` | list only, editable | sequence, name. 4 seeded. No company_id | LIST | hr manager |
| Yearly claim limits | `pb_expense_allowance.action_pb_expense_allowance` | list only, editable (`allowance_views.xml:4-42`) | year, product_id, employee_id, amount, currency_id, note, company_id. 0 seeded. Co.: `in` | LIST | expense manager, payroll base manager |
| How claims are paid | `pb_expense_payroll.action_pb_expense_pay_setup` | TransientModel form, target new (`pay_setup_views.xml:35`) | `paid_by` radio, `allow_over` (inherited `allowance_views.xml:46-60`), Save. One value per company, stored on res.company | CHOICE | the transient grants CRUD to `base.group_user`; the real gate in `action_save` is unknown |

## Insights, Compliance, Talent, Learning › Settings

| Page / Step | Ref | Opens | Details | Class | Write |
|---|---|---|---|---|---|
| Insights / Report definitions | `report_builder` (lens) | `props.select`, which switches the Insights hub lens → PbReportBuilder (`report_builder.js:798-806`) | 817 lines, supports `embedded` (`report_builder.xml:8`) | BUILDER | `REPORT_BUILDER_GATE` (`:28`) |
| Compliance / Young worker rules | `pb_young_worker.action_pb_young_worker_rule` | list,form (`young_worker_views.xml:56`) | company_id, name, night_from, night_to, active. Nested band_ids: age_min, age_max, max_hours_day, max_hours_week, ot_blocked, night_blocked, note. One per company, created by a hook (`young_worker_rule.py:40-52`). Co.: `'|'` | CHOICE (night window) + a small LIST (age bands) | payroll manager, system |
| Talent / Goal years | `pb_goals.action_pb_goal_cycle` | list,form | name, company_id, date_start, date_end, mid_year_date, submission_days, state (workflow buttons). About one per year per company. Co.: `'|'` | LIST | goals user (no delete), manager, admin |
| Talent / Goal templates | `…action_pb_goal_template` | list,form | sequence, name, title, job_ids, department_ids, company_id. Form adds description, kr_titles, note, active. 0 seeded | LIST + drawer for the long text | goals user, manager, admin |
| Talent / Review forms | `reviews/review_forms` | `pb_review_forms_studio` → `review_forms_studio.js:311` | 5-step guided screen | BUILDER | gate `pb_goals.group_goals_user`; server `pb.review.forms` |
| Talent / Question library | `voice/voice_library` | `pb_voice.action_pb_voice_library`, list only, editable (`voice_views.xml:42`) | sequence, text, kind, theme, options, company_id, active. 15 seeded. Co.: `'|'` | LIST | `hr.group_hr_user`, system |
| Learning / Report pack | `learning/report_pack` | all five Learning steps open tag `pb_training_settings`, each on its own tab via `pb_settings_tab` (`learning_settings.xml:14-44`) → `learning_settings.js:184` (template 187 lines) | report_pack, report_pack_period, report_pack_email, preview, send test | CHOICE | `settings_set` is for the head of training only, `pb_training.group_training_admin` (`learning_settings.js:14-15`) |
| Learning / Reminders | `learning/reminders` | same | reminders, cert_reminders, manager_days, hr_days, renew_before, enforce_cap (exact tab for each field: `learning_settings.xml:88-120`) | CHOICE | same |
| Learning / Feedback | `learning/feedback` | same | feedback_on, followup_on, followup_days | CHOICE | same |
| Learning / Country packs | `learning/country_packs` | same; this tab embeds `PbRequiredSettings packsOnly` (`required_settings.js`, 119 lines) | list of packs | LIST | same |
| Learning / Day one | `learning/day_one` | same | day1 switch (+ `day`) | CHOICE | same |

## Finding 1: how a client action can be mounted inside another OWL component

- **HubShell lenses are the main precedent.** `pb_hub/static/src/xml/hub_shell.xml:165-167` renders `<t t-component="lensDef.Component" t-props="lensProps"/>`. The props are built at `hub_shell.js:590-623` (and `:520-527` for tab lenses) as `{embedded: true, ...def.props}`, which the code calls "the W17 contract" ("suppresses only the chrome the hub already owns").
  - Components that are both client actions and lenses: PbPayScreen (`pay_palette.js:46-51`), PbShiftPatterns (`patterns_palette.js:45`), PbHiringSetup (`hiring_hub.js:103`), PbAccessBoard (`access_studio.js:447`), PbReportBuilder (`report_builder.js:803`), SharedCalendar (`shared_calendar.js:286-288`).
- **Mission lenses.** `pb_mission/static/src/xml/pb_mission.xml:155-158` renders `t-component="xl.Component"`, with default props `{embedded:true}` (`pb_mission.js:465`). Two components are registered as both an action and a `pb_mission_lens`: OvertimeCeilings (`pb_workforce_workspace/static/src/ceilings.js:85-88`) and WorkforcePanel (`workspace.js:213-218`, lens props `{mode, embedded:true}`).
  - WorkspaceSettings itself is mounted both ways: as a HubShell lens (`workspace_settings.js:237-240`) and as a mission lens (`workspace.js:31-34`).
- **A panel embedded inline as a child.** `ApprovalSchemePanel embedded="true"` is used in `pb_blueprint/static/src/xml/connect.xml:156-167` and `matrix_room.xml:470-474`. `PbRequiredSettings packsOnly` is used inside PbLearningSettings (`learning_settings.xml:145`).
- **Embedding act_window views inline.** `PremiumRecordForm` (`pb_form_studio/static/src/js/record_form.js:108-170`) mounts `<View type="form">` with `useSubEnv({config:{...getDefaultConfig(), noBreadcrumbs:true}})` (`:140`). It is used at `pb_workforce_workspace/static/src/workspace.xml:42`, and `WorkforcePanel` does the same at `workspace.js:101`.
- **`registry.category("actions").get(tag)` for embedding: not used anywhere** outside Odoo's own tests (`web/static/tests/.../load_state.test.js`).
  - The `payai_settings_*` "actions" are functions that open a Dialog, so they cannot be mounted. The `ProviderSettings` component needs `purpose`, `title` and `close` props.
- **Where to mount in Settings.** `settings_studio.xml:100-103` renders `SettingsInline` and then a `step-extra` slot. The slot is already used by the main hub at `settings_hub.xml:47`.
- **Caveat for every embed.** Lens props do not include `action`. `hubBack(props)` then returns `{fromStack:true}` (`hub_nav.js:149-155`). `HubBackChip` still shows if the host has an earlier breadcrumb (`hub_nav.js:225-228`, `hub_shell.xml:226`). So a `t-if="back"` guard alone does not hide the chip.

## Finding 2: what each BUILDER reads and draws that would need hiding

| Builder | Reads `props.action` / URL / action state | Its own header or back chip | Handles `embedded` already? |
|---|---|---|---|
| Formula Studio | `props.action` params/context: config_id, open_wizard, pbfs_readonly (`formula_studio.js:582-590`) | chip `studio.xml:35` | no |
| Integrations | context (`integrations.js:65`) | chip `integrations.xml:18`; `integration_onboarding.xml:19` | no |
| Mapping | context (`mapping_studio.js:187`); `publishPlace` uses `props.action.tag` (`:330`) | chip `mapping_studio.xml:13` | no |
| Tenants | — | chip `tenants.xml:12` | no |
| Access board (Access, Nav) | context `pb_lens`, `pb_edit_role`, `pb_screen_id` (`access_board.js:186, 282, 1498`) | chip `access_board.xml:50`; h2 hidden when embedded (`:51`) | partly |
| Blueprint | params/context (`blueprint.js:58-59, 239`); `setDisplayName` (`:60`); **writes the URL with `router.pushState`** (`:287`) | chip always drawn in `header.pbbp-top` (`blueprint.xml:22,30`) | no |
| Approval matrix | `props.action.params` (`matrix_room.js:67`); `setDisplayName` (`:70`) | chip `matrix_room.xml:59` | no |
| Tenancy pages | — | chips `whats_new.xml:9`, `plan_usage.xml:9`, `support.xml:37` | no |
| Vendors | — | chip `vendors_board.xml:44`; h2 hidden when embedded (`:45`) | partly |
| Workflow Studio | reads **and writes** `this.props.action.context` (`workflow_studio.js:20-29, 39`). This will throw if `props.action` is undefined | iframe; no chip | no |
| Field library | context (`field_library.js:72`) | header `field_library.xml:9-12` | no |
| Page builder | `context.pb_back` (`page_builder.js:667-668`) | studio bar `page_builder.xml:14` | no |
| Group room | context (`group_room.js:357`); `setDisplayName` (`:103`) | chip `group_room.xml:55` | no |
| Bank layouts | — | `<h1>` at `bank_layouts.xml:9` | no |
| Statutory | context (`statutory.js:67`) | chip + h1 `statutory.xml:16-17` | no |
| PbPayScreen (pay scales) | context `pb_tab` (`pay_hub.js:210`); `setDisplayName` (`:274, :414`) | chip `pay.xml:20` | yes (`:301, :329`) |
| Doc Studio | context (`doc_studio.js:112`) | chip + hero `doc_studio.xml:20-25` | no |
| Journeys | — | chip `journeys.xml:38` | yes: `back` is null when embedded (`journeys.js:70`); header hidden (`journeys.xml:37`) |
| PbHiringSetup | props `setupFocus`/`setupCountry`; `setDisplayName` (`hiring_setup.js:31-32`) | h1 header `hiring_setup.xml:19-21`; no chip | no |
| Hiring forms | context (`hiring_forms.js:41`); `setDisplayName` (`:38-39`) | header `hiring_forms.xml:22-25` | no |
| SetupStudio (Workforce) | context `pb_wfs_step`, `router.current`, `updateActionState` (`setup_studio.js:191, 218-220, 251`) | chip in the GuidedStudio `back` slot (`setup_studio.xml:17`). **It is itself a GuidedStudio shell**, so embedding it would put one shell inside another | no |
| Shift patterns | — | h1 hidden when embedded (`patterns_board.xml:15, 33`) | yes |
| Report builder | — | hero `report_builder.xml:25-27`; `--embedded` class (`:8`) | yes |
| Review forms | — | chip in its header (`review_forms_studio.xml:30-31`) | no |
| Learning settings | context `pb_settings_tab` (`learning_settings.js:48`) | chip behind `hasBack` (`learning_settings.xml:12`) | no |
| CalendarAdmin | — | chip behind `hasBack` + h1 (`shared_calendar.xml:38, 40`) | no |

**Unknown:**
- The exact list/form columns for `res.company` and `res.currency.rate`, because core `base` is not in this repo.
- The server-side write checks for the client-action builders (hiring, review forms, workforce studio, bank layouts, calendar admin) and for `pb.expense.pay.setup.action_save`.
- Record counts for pay bands, clock connectors and attendance policies; the counts given for them are guesses.