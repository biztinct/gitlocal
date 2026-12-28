# Client set-up match audit · 19.0.16.9.0

The Answers page and the requirements document check the administrator’s recorded answer for the same company, question and revision. The table covers all 48 registered packs. Each row names the values compared with the current setting. Only a confirmed match with the current setting reads **Saved in settings**. If the setting has changed or cannot be checked, the answer reads **Sent for review** and returns to Draft in the document. A real save keeps its separate history and Undo checks.

## What the comparison uses

| Pack | Values compared |
|---|---|
| `leave_unit` | Leave type ID and unit |
| `leave_hr_only` | Leave type ID and HR-only switch |
| `leave_document` | Leave type ID and document requirement |
| `leave_past_dates` | Leave type ID, past-date permission and HR alert when included |
| `leave_limits` | Leave type ID, maximum balance and permission to take leave early |
| `leave_service_steps` | Leave type ID, years of service and extra days |
| `leave_pay` | Leave type ID and the reviewed pay and funding fields |
| `leave_allowance` | Leave type ID and the reviewed entitlement and earning fields |
| `leave_extra_checks` | Unpaid leave and pay run checks |
| `leave_kinds` | Leave type IDs and on/off choices. Translated labels do not identify existing types |
| `leave_starters` | Country and selected starter keys already added |
| `leave_approval` | Scope, ordered approval steps and long-leave threshold if supplied |
| `approval_route` (registered as `approval_path`) | Reviewed route against the published decisions, order and conditions. Ignore translated step titles and version keys |
| `approval_holders` | Role and scope, holder and backup IDs or lead and group members |
| `approval_cover` | Principal and delegate IDs, dates, roles and reason |
| `shifts` | Named shifts, start, finish and unpaid minutes |
| `late` | Mode and late-arrival bands by group |
| `rule_clock_window` | Minutes allowed before and after a shift |
| `rule_night` | Night switch, time range and extra rate when enabled |
| `rule_rates` | Reviewed pay rates from the active rules |
| `rule_shifts` | Shift IDs, overtime start, break starts and durations |
| `overtime_rules` | Effective date and reviewed rules with times calculated against current shift finishes |
| `ot_limits` | Company overtime caps |
| `workforce_menu` | Workforce menu switch |
| `clock_extra_hours` | Extra hours switch |
| `clock_handling` | Pairing window, duplicate interval, direction, encryption and alert address |
| `self_service_time` | Staff clock and project-time switches |
| `hours_for_pay` | Approved-week choice and applicable pay run block |
| `work_weeks` | Named week, ordered days and shift IDs |
| `repeating_roster` | Named rotation, start date and ordered shift cycle |
| `shift_cover` | Reviewed staffing requirements by department and shift |
| `schedule_budget` | Reviewed scheduling limits for each selected scope |
| `days_off` | Reviewed calendar entries and their dates |
| `week_people` | Recorded employee IDs, week, effective date, cycle position and replacement choice |
| `late_groups` | Recorded employee IDs, group and presence of an assigned policy |
| `payday` | Original scheme, payday rule and applicable day |
| `pay_closing_day` | Original scheme, closing rule, day or offset and late-input choice |
| `pay_change_alert` | Pay change percentage |
| `other_name_account` | Bank account name policy |
| `tax_year_start` | Recorded scheme IDs and first tax month |
| `normal_days` | Recorded scheme IDs, calculation basis and fixed days when applicable |
| `pay_month_dates` | Recorded scheme and company months, closing dates, paydays and reminders |
| `company_details` | Reviewed legal details, address and country IDs, contacts or logo presence, including blanks resolved at review |
| `joiner_note` | Reviewed meeting place and items to bring |
| `job_levels` | Original job and level names in the source language |
| `cost_centres` | Team ID and linked cost centre code and name |
| `people_scope` | Administrator only. Person, scope and selected restriction. Client status stays private |
| `site_brand` | Manual note. No settings match is recorded |

## Checks and limits

The recheck uses the stored reviewed value. It never sends resolved employee IDs to the client. Dates, empty optional values, equal numbers and independently keyed rows compare by value. Approval order and the order of days in a rotation still matter. For self-service time, hours for pay, pay alerts and account-name policy, the server checks the recorded company and question before a read-only comparison with administrator access. Only the match result is returned. The same check now covers both Answers views, approval routes and the requirements document. An unavailable setting, missing record, refused lookup or failed comparison sends the answer back for review. A private comparison can still confirm equality without revealing the setting. Archived schemes keep their original IDs. A staff member who leaves makes an assignment invalid.

Client-page tests in `tests/test_guided_client.py` cover leave, the approvals table, approval cover, shifts, working weeks, week assignments, late groups, pay schemes, pay alerts, month dates, logos, job levels and cost centres. The tests include an archived job, an archived shift, a renamed cost centre and a pay alert that cannot be read. Each changes the setting after opening the matching answer and checks the page again. The family tests also check the requirements document. The approvals table test checks the row and summary together. The private access and manual branding tests cover the two exceptions. Database and browser runs are still due.
