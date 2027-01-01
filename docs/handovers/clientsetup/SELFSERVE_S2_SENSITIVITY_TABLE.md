# Who can apply a setting

Only the main contact named when an administrator enabled client applying can use it. Changing the main contact or who answers switches it off. The administrator must still have permission when the contact presses Apply.

Everyday mode allows everyday settings. All mode adds pay, approvals and access. The team handles private settings, staff roles, the site look and questions without a pack. A shared setting is eligible only on a site with one active company. The table shows the declared class and the additional limits at the client door. The approval_path key selects approval_route.

| Pack key | Questions | Sensitivity | Client door | Reason |
| --- | --- | --- | --- | --- |
| `agency_wait` | OP-07 | everyday | team | Sets when an agency may submit an applicant again. Current settings are private. |
| `approval_cover` | AR-04 | approvals | approvals | Chooses who acts for an absent approver. |
| `approval_holders` | AR-03 | approvals | approvals | Appoints people to approval responsibilities. |
| `approval_path` | AP-01, AP-02, AP-03, AP-04, AP-05, AP-07, AP-08, AP-09, AP-11, AP-12, AP-13, AP-14, AP-15, AP-16, AP-17, AP-18, AP-19, AP-22, AP-23, AP-24, AP-25, AP-28, AP-29, AP-30, AP-31, AP-32, AP-33, AP-34, AP-35, AP-36, AP-37, AP-38, AP-39, AP-40, AP-41, AP-42, AP-43, AP-44, AP-45, AP-46, AP-48, AP-50, AP-51, AP-52, AP-53, AP-54, AP-55, AP-56, AP-58, AP-59, AP-60, AP-61, AP-62, AP-63, AP-64, AP-65, AP-66 | approvals | approvals | Changes who signs off a request. Only the team can remove all checks from any route. |
| `ask_hr_owner` | CM-03 | access | team | Chooses who receives staff questions sent to HR. Current settings are private. |
| `budget_people` | HI-13 | access | team | Chooses who is told when a hiring request exceeds its budget. Current settings are private. |
| `certificate_reminders` | LE-10 | everyday | team | Schedules reminders before certificates expire. Current settings are private. |
| `claim_over_limit` | EX-03 | pay | pay | Controls claims above a spending allowance. |
| `claim_payment` | EX-07 | pay | pay | Determines how approved expenses are paid. |
| `claim_year_limits` | EX-02 | pay | pay | Sets the annual expense allowance. |
| `clock_extra_hours` | WF-20 | pay | one company | Selects how extra hours are counted for pay. |
| `clock_handling` | WF-23 | team | team | Can turn off the encrypted connection required for clocks. |
| `company_details` | CO-01, CO-02, CO-03, CO-04 | everyday | everyday | Updates the company profile. A change of country stays with the team. |
| `cost_centres` | PE-04 | pay | pay | Sets the codes used to allocate staff costs. |
| `country_courses` | LE-01 | everyday | team | Assigns courses according to the country of work. Current settings are private. |
| `course_feedback` | LE-12 | everyday | team | Chooses how to collect feedback after training. Current settings are private. |
| `course_limit` | LE-11 | everyday | team | Caps the number of courses assigned each morning. Current settings are private. |
| `course_reminders` | LE-09 | everyday | team | Schedules reminders about unfinished training. Current settings are private. |
| `days_off` | WF-05 | pay | pay | Planned shifts become holiday shifts and payroll counts paid holidays. |
| `hiring_people` | HI-01 | access | team | Assigns recruiters and hiring leads who can see applicants by country. Current settings are private. |
| `hours_for_pay` | AT-05 | team | team | Can let payroll use hours without waiting for their approval. |
| `interview_rules` | OP-02 | team | team | Can remove the lock that stops candidates moving on before the last interview result. Current settings are private. |
| `job_levels` | PE-03 | everyday | everyday | Maintains the list of job levels. |
| `joiner_note` | PE-15 | everyday | everyday | Sets the instructions new staff receive. |
| `joining_list` | HI-16 | everyday | team | Sets tasks to complete before a new hire starts. Current settings are private. |
| `joining_papers` | OP-05 | everyday | team | Sets document timing and automatic invitations across companies. Current settings are private. |
| `late` | WF-07 | pay | pay | Publishes pay deductions for late arrival. |
| `late_groups` | WF-08 | pay | pay | Assigns staff to groups with different late deductions. |
| `learning_guide` | LE-16 | everyday | team | Shows or hides the learning guide in the menu. Current settings are private. |
| `leave_allowance` | LV-05 | everyday | everyday | Sets how many leave days people earn and when. |
| `leave_approval` | AP-27 | approvals | one company | Sets the approval steps for leave requests. |
| `leave_document` | LV-11 | everyday | everyday | Sets when to remind staff about supporting documents. |
| `leave_extra_checks` | LV-15 | approvals | approvals | Adds extra checks by HR or payroll to selected absences. |
| `leave_hr_only` | LV-03 | access | access | Restricts who can enter particular kinds of leave. |
| `leave_kinds` | LV-02 | everyday | everyday | Creates or switches kinds of leave on and off. |
| `leave_limits` | LV-08 | everyday | everyday | Sets balance limits and whether leave may be taken early. |
| `leave_past_dates` | LV-10 | everyday | everyday | Controls backdated leave requests and notices to HR. |
| `leave_pay` | LV-13 | pay | pay | Determines how much pay continues during leave and who funds it. |
| `leave_service_steps` | LV-07 | everyday | everyday | Adds leave days for longer service. |
| `leave_starters` | LV-01 | everyday | everyday | Adds the selected country’s standard kinds of leave. |
| `leave_unit` | LV-04 | everyday | everyday | Sets whether leave is requested in days, half days or hours. |
| `normal_days` | AT-06 | pay | pay | Sets the number of days used to calculate daily pay. |
| `ot_limits` | WF-12 | pay | pay | Sets limits on overtime hours. |
| `other_name_account` | OP-16 | team | team | Can remove the safeguard that excludes accounts in a different name from bank files. |
| `overtime_rules` | WF-13 | pay | pay | Publishes the rules for overtime and related allowances. |
| `pay_change_alert` | PY-12 | team | team | A zero threshold switches off the pay change warning. |
| `pay_closing_day` | PY-03 | pay | pay | Sets the cutoff for payroll changes. |
| `pay_month_dates` | PY-04 | pay | pay | Sets the dates used for each pay run. |
| `payai_actions` | WS-16 | access | team | Controls whether the assistant can look up information or prepare changes for staff. Current settings are private. |
| `payday` | PY-02 | pay | pay | Sets when staff receive their pay. |
| `people_scope` | CO-09 | access | team | This shared setting can affect several companies. Current limits are private. Cross-company changes are always refused. |
| `policy_questions` | WS-17 | access | team | Controls whether staff can ask about policies and how often. Current settings are private. |
| `repeating_roster` | WF-03 | everyday | everyday | Creates patterns for repeating work schedules. |
| `review_date` | TA-06 | access | team | Sets when staff can see their reviews. Current settings are private. |
| `review_scores` | TA-05 | pay | team | Sets the score used for pay reviews. Current settings are private. |
| `rule_clock_window` | WF-09 | pay | pay | Changes which clock readings count toward paid hours. |
| `rule_night` | WF-10 | pay | pay | Sets the extra pay for night work. |
| `rule_rates` | WF-11 | pay | pay | Changes overtime rates. |
| `rule_shifts` | WF-06 | pay | pay | Publishes shift rules that affect paid time. |
| `schedule_budget` | OP-13 | everyday | everyday | Sets the weekly budget for planning a roster. |
| `self_service_time` | WF-24 | access | access | Grants staff access to clocking in and recording project time. |
| `sheet_details` | IN-07 | team | team | Can let imported personal details bypass approval. Current settings are private. |
| `shift_cover` | WF-26 | everyday | everyday | Sets the number of people needed for a shift. |
| `shifts` | WF-01 | pay | pay | Unpaid breaks affect paid hours and draft rules are updated. |
| `site_brand` | CO-05 | team | team | The team changes the site name and colours by hand. |
| `tax_year_start` | PY-19 | pay | pay | Sets the first month for payroll tax calculations. |
| `training_reports` | LE-13 | access | team | Chooses who receives reports about staff training. Current settings are private. |
| `trip_cost_types` | EX-05 | everyday | one company | Maintains the list of travel expense categories. |
| `week_people` | WF-04 | everyday | everyday | Assigns people to work weeks. |
| `work_weeks` | WF-02 | everyday | everyday | Defines the working days in a week. |
| `workforce_menu` | WF-30 | everyday | everyday | Changes how the Workforce menu is arranged. |
