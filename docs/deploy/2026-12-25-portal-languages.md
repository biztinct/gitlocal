# Employee portal and Recruit translations

## What changed

The employee portal now loads the Wall’s browser translations, uses the selected language in attendance replies, and translates unchanged built-in leave names while preserving employer labels. Training counts, time units, empty states, trip approvers and long descriptions received additional checks. The new Indonesian Learn catalog supplies Recruit onboarding, walkthroughs and screen help.

The translation pass reused existing catalogs, the Vietnamese refresh tools, VIFIX checks and the Hiring catalogs. Machine translation helped fill missing strings in public code. Review focused on the employee and recruiter journeys. This was a targeted pass. It did not include a native-speaker review of every message or a walkthrough of every possible configuration. The blocked approval, leave and Client Set-up changes remain separate.

| Catalog work | Vietnamese | Indonesian |
|---|---:|---:|
| Locale files touched | 75 | 24 |
| Newly populated source messages after template merge | 5,952 | 2,600 |
| Of those, core portal modules | 379 | 1,387 |
| Additional contexts for existing translations | 196 | 40 |

Core portal counts include the employee modules prefixed with `pb_me_`, Ask HR, employee workforce and login language. Counts are per module and exclude identical translations. The separate attendance browser script gained Indonesian wording for 492 distinct phrases plus dynamic messages. The Indonesian total includes 433 Learn entries covering the Recruit guides and shared controls. The existing Recruit catalogs already covered most board messages.

## Isolated checks

All 108 changed PO and POT files compiled with msgfmt. The Vietnamese scan found no new placeholder, marker or template merge failures. Checked placeholders, HTML, JavaScript syntax and XML. All 20 selected Odoo tests passed. They cover workforce and leave, employee home, the Wall, expenses, project time and trips. A concurrent asset build interrupted one earlier run, so the successful tests and browser checks ran separately. Earlier imports on the disposable clone preserved wording from the first test revision. The final browser check used the original source translations and Training templates on the isolated database before the normal upgrade. The release preserves existing language overrides.

### Playwright functional checks in Chrome

- Demo River opened the Wall, filtered to an empty category, opened the composer, submitted a post and verified it after reload in both languages. The thank-you drawer also opened. The employee walkthrough visited Home, Leave, Clock, Trips, Project time, Requests, Training, Payslips and Profile. Checks included the language URL, standard leave names, translated trip approvers, weekly save action and training explanation.
- Demo Avery opened attendance review, opened the shift drawer for a team with Demo Taylor and switched between Vietnamese and Indonesian. Both directions passed.
- Demo Recruiter opened Recruit and the public jobs page with editing permission. The welcome card, first tour step, feedback question and careers edit bar appeared in both languages. Next opened step two and Back returned to step one. No invitation, notification or real application was submitted.

### Playwright visual measurements

At widths of 1440, 1280, 768 and 390 pixels, the sampled pages had no horizontal document overflow. Minimum measured contrast in the sampled text was 5.56:1 on the Wall, 6.34:1 in the active composer including hover, 5.37:1 on Home, 5.31:1 on Leave, 5.25:1 in attendance review, 5.07:1 in the shift drawer and 4.76:1 on the Recruit board. Disabled composer controls were checked separately. The primary post button used 14px Inter, 7px by 11px padding and a visible 3px keyboard focus outline.

### Chrome visual review

Used My Home as the portal reference. Inspected the longer labels, leave type cards, empty states, Wall composer and thank-you controls, attendance, shift selection, Training and Recruit. The translated walkthrough originally pushed Next below the visible area at 1280 × 740. The card now uses the available height and scrolls internally. Its bottom measured 716.5px after the fix. The guide also fit 1440 × 850, 768 × 850 and 390 × 844. All 118 Learn checks passed after updating an outdated test to verify all three current translated field explanations. Closed the dedicated test browser and removed the disposable clone, its files and the test connection.

The general Indonesian workspace loading message and some shared release notices still use English. Existing site translations and user-supplied names may be preserved during a normal upgrade. The browser checks sampled representative workflows.

## Release on 25 December 2026

At 01:01 Sydney the owner approved this combined release after 01:00, once the checks passed. The slowest combined clone run took 155.46 seconds including startup. The estimate changed from 13–27 minutes to 16–33 minutes as the measured time changed. Scope remained 79 shared modules with 36 selected upgrades across all six databases and one shared restart. The release used freshly verified nightly backups. The previous files were saved. No rollback was needed.

- The released revision was `f0db5cd83` on `origin/19.1`. The release ID was `pbrel-20261224-142604-90773`.
- Implementation and test commits were 79cb7485d, 037544c38, 32f53e3b3, 5a189d073, 950c0443a, d0bc7b92f, fd896d00f, e7300396b, b8d7cfcc7, b93183fa0, 270b5efe8.
- The server logged completion at 01:39 Sydney, with 753 seconds of downtime and 799 seconds total. The local SSH status stream stalled. A separate read-only connection confirmed the server's completed result of `OK` and all six clean upgrade logs.
- A second read-only inspection matched 3,594 files in the 79 deployed directories and all 474 installed module versions. Availability checks passed. No release was skipped within this scope.

| Database | Upgrade time | Logged errors | Sign-in check |
|---|---:|---:|---|
| payobook | 146 s | 0 | HTTP 200 |
| payobook_template | 113 s | 0 | Internal HTTP 200, public HTTP 404 as expected |
| p0clone | 115 s | 0 | HTTP 200 |
| rize | 117 s | 0 | HTTP 200 |
| sudima | 116 s | 0 | HTTP 200 |
| boustead | 111 s | 0 | HTTP 200 |

### Verified module versions

Each listed version matched on all six databases. The action shows what the release requested directly. Odoo may also refresh installed dependants using their deployed files.

| Module | Installed version | Requested action |
|---|---|---|
| `biz_errors` | 19.0.1.1.0 | Refresh files |
| `biz_geo_tracking` | 19.0.1.0.0 | Refresh files |
| `biz_week_grid` | 19.0.2.1.0 | Refresh files |
| `pb_ask_hr` | 19.0.1.3.1 | Upgrade |
| `pb_assets` | 19.0.1.4.1 | Upgrade |
| `pb_attendance_policy` | 19.0.1.7.0 | Refresh files |
| `pb_blueprint` | 19.0.1.11.10 | Refresh files |
| `pb_business_trip` | 19.0.1.7.0 | Upgrade |
| `pb_clock` | 19.0.1.7.2 | Upgrade |
| `pb_comp_ben` | 19.0.1.8.3 | Upgrade |
| `pb_contract_lifecycle` | 19.0.1.3.7 | Refresh files |
| `pb_contract_rules` | 19.0.1.0.3 | Refresh files |
| `pb_dashboard` | 19.0.2.3.4 | Refresh files |
| `pb_decision_room` | 19.0.4.4.2 | Refresh files |
| `pb_driver_checkin` | 19.0.1.6.0 | Refresh files |
| `pb_employee_vault` | 19.0.1.6.9 | Refresh files |
| `pb_ess_workforce` | 19.0.1.9.1 | Upgrade |
| `pb_expenses_hub` | 19.0.1.2.0 | Refresh files |
| `pb_explorer` | 19.0.2.10.0 | Upgrade |
| `pb_form_lines` | 19.0.1.1.1 | Upgrade |
| `pb_form_studio` | 19.0.1.8.2 | Upgrade |
| `pb_form_studio_contracts` | 19.0.1.7.1 | Refresh files |
| `pb_form_studio_lists` | 19.0.1.1.0 | Upgrade |
| `pb_formula_studio` | 19.0.1.218.5 | Upgrade |
| `pb_goals` | 19.0.1.6.1 | Upgrade |
| `pb_govt_reports` | 19.0.1.4.5 | Refresh files |
| `pb_group` | 19.0.2.6.0 | Upgrade |
| `pb_helpdesk` | 19.0.1.1.0 | Upgrade |
| `pb_hiring` | 19.0.2.50.2 | Upgrade |
| `pb_hr_comm` | 19.0.1.2.1 | Upgrade |
| `pb_hr_flow` | 19.0.1.3.0 | Refresh files |
| `pb_hr_payroll_formula` | 19.0.1.176.4 | Upgrade |
| `pb_hr_payroll_vietnam` | 19.0.1.2.7 | Refresh files |
| `pb_hub` | 19.0.1.13.4 | Refresh files |
| `pb_import_wizard` | 19.0.1.4.2 | Refresh files |
| `pb_insights` | 19.0.5.4.4 | Refresh files |
| `pb_insights_hub` | 19.0.1.3.1 | Refresh files |
| `pb_integrations` | 19.0.1.16.1 | Refresh files |
| `pb_learn` | 19.0.20.13.58 | Refresh files |
| `pb_lifecycle` | 19.0.1.23.1 | Upgrade |
| `pb_loans` | 19.0.1.1.0 | Upgrade |
| `pb_login_language` | 19.0.1.0.1 | Upgrade |
| `pb_me_attendance_review` | 19.0.1.5.0 | Upgrade |
| `pb_me_expense` | 19.0.1.2.3 | Upgrade |
| `pb_me_portal` | 19.0.3.12.2 | Upgrade |
| `pb_me_portal_comm` | 19.0.1.2.2 | Upgrade |
| `pb_me_portal_website` | 19.0.1.5.2 | Refresh files |
| `pb_me_project_time` | 19.0.1.0.1 | Upgrade |
| `pb_me_trip` | 19.0.1.1.2 | Upgrade |
| `pb_mission` | 19.0.1.14.5 | Refresh files |
| `pb_offboarding` | 19.0.1.6.1 | Upgrade |
| `pb_onboarding` | 19.0.1.5.4 | Upgrade |
| `pb_payai_actions` | 19.0.4.2.5 | Refresh files |
| `pb_payhub` | 19.0.1.7.0 | Refresh files |
| `pb_payroll_ai_insights` | 19.0.3.18.0 | Upgrade |
| `pb_payroll_templates` | 19.0.1.7.1 | Refresh files |
| `pb_payrun_ledgers` | 19.0.1.4.0 | Refresh files |
| `pb_payrun_wizard` | 19.0.1.49.3 | Refresh files |
| `pb_payruns` | 19.0.3.6.4 | Refresh files |
| `pb_payslip` | 19.0.1.4.0 | Refresh files |
| `pb_people` | 19.0.1.3.14 | Refresh files |
| `pb_people_advanced` | 19.0.1.2.2 | Refresh files |
| `pb_people_hub` | 19.0.2.2.0 | Refresh files |
| `pb_pip` | 19.0.1.4.1 | Upgrade |
| `pb_probation` | 19.0.1.6.2 | Upgrade |
| `pb_retro` | 19.0.1.2.0 | Refresh files |
| `pb_rnr` | 19.0.1.4.2 | Upgrade |
| `pb_schedule` | 19.0.1.11.0 | Refresh files |
| `pb_scheme_map` | 19.0.2.10.0 | Upgrade |
| `pb_settings` | 19.0.1.22.7 | Upgrade |
| `pb_source_atlas` | 19.0.1.15.0 | Refresh files |
| `pb_team` | 19.0.2.0.0 | Refresh files |
| `pb_time_hub` | 19.0.1.12.0 | Refresh files |
| `pb_timesheet_approval` | 19.0.1.1.2 | Refresh files |
| `pb_today` | 19.0.1.6.1 | Refresh files |
| `pb_training` | 19.0.1.15.3 | Upgrade |
| `pb_updates` | 19.0.1.11.2 | Upgrade |
| `pb_workforce_setup` | 19.0.1.9.5 | Refresh files |
| `pb_workforce_workspace` | 19.0.1.2.1 | Refresh files |
