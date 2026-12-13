# Client set-up question bank

Owner review copy · 13 December 2026 · product baseline `2fe8b2dcf`

The question is the line a person sees. The answer column says exactly what to collect. A list can grow, and an answer can vary by company, country, staff group and start date wherever the destination supports it. Every choice includes **Something else**. A free answer keeps the person's words for review. Offer a file when it is easier to send an existing table, policy or blank example. Assign optional areas only when the client uses them.

The destination column is for the implementation team. A model identifies where a setting lives. A named method identifies an existing product operation. A model alone does **not** authorize an automated write. Keep the answer for the responsible administrator until an approved facade can apply it. **Needs you** means a person must finish the job, possibly in the platform workspace. **No setting** means keep the requirement and its source. A past-data upload, a person's permission to connect a calendar and a proposed launch date are evidence or tasks in their own right.

Start with Workspace, Company and People. Ask the administrator which further sections apply. Put the owner and due date against each selected topic in Plan. The detailed questions below also serve as the coverage register for optional setup screens. They do not all belong in every invitation.

## Your workspace

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| WS-01 | What short web address would you like your people to use? | Words · preferred name | Needs you · platform `pb.tenant.slug` | Main contact |
| WS-02 | Do you want people to use an address your company already owns? | List · host name, priority, person who manages it | Needs you · platform `pb.tenant.domain` | IT lead |
| WS-03 | Who will look after the workspace after launch? | List · full name, work email, deputy | Needs you · platform `pb.tenant` administrator details. Invite with restricted client access during set-up. An administrator handles staff access separately at launch. | Main contact |
| WS-04 | Which parts of Payobook will your company use? | List · areas and plan, country, number of people, trial end date if agreed | Needs you · platform `pb.tenant`, `pb.tenant.feature`, `pb.plan` | Main contact |
| WS-05 | Who should receive the bills? | Words · billing email, company and currency | Needs you · platform `pb.tenant.billing_email` and agreed plan | Finance |
| WS-06 | When do you want people to start using Payobook? | Words · target date and sign-off contact | No setting for a scheduled launch · administrator completes the existing go-live check | Main contact |
| WS-07 | How far back should we bring your records? | List · area, first period, source and owner | No single setting · separate imports, opening balances and clock history dates | Main contact |
| WS-08 | How will people sign in? | Choice · work login or local account, permitted email domains | Settings · `res.config.settings.pb_save_section` (zoho_sso) | IT lead |
| WS-09 | Which Zoho region and work email domains should we use? | List · region, domains, match existing accounts by email, page after sign-in | Settings · zoho_sso section. IT enters connection credentials in its protected screen. | IT lead |
| WS-10 | Which address and name should people see on email from Payobook? | Words · sender name and permitted address | Settings · `pb.settings.email_sender_save`, `pb.company.mail.settings` | IT lead |
| WS-11 | Will you use your own mail service? | Choice · service, host, port, encryption, account owner, enabled | Settings · `pb.company.mail.settings.action_save`. Credentials entered in mail settings only. | IT lead |
| WS-12 | Which message should a person receive to reset their password? | File · approved wording and language | Settings · `pb.company.mail.settings.reset_template_id` | IT lead |
| WS-13 | May Payobook support request access to help your team? | Choice · policy and approving person | Support Access · `pb.support.access` and approval process. Each actual session needs its own grant. | IT lead |
| WS-14 | Should example people be available for training? | Choice · yes or no, who approves | Demo data · `pb.demo.seed` and demo approval route. No automatic seed or removal. | Main contact |
| WS-15 | Which AI service may your company use, and for which tasks? | List · provider, model, purpose, custom service address, time limit, answer length, creativity, icon and enabled state | AI providers · `payroll.ai.config`. Administrator connects the account privately. | IT lead |
| WS-16 | May PayAI look things up, prepare changes or make decisions for staff? | Choice per action · look, prepare, decide, voice confirmation | Settings · `res.config.settings.pb_save_section` (payai_can_act). Client set-up suggestions always need a person. | IT lead |
| WS-17 | May staff ask questions about company policies, and how many each day? | Rules · enabled, daily limit per person and per company | Application settings · `res.config.settings.pb_policy_ai_on`, person and company day limits | HR lead |
| WS-18 | Which menus should each role see after launch, and in what order? | List · role, sections, screens and order | Access and navigation · `pb.sidebar.section`, `pb.sidebar.item`, `pb.access.profile` | IT lead |
| WS-19 | Which people need which roles, companies and time away cover? | List · person, role, company, access dates, reason, cover | Access · `pb.access.grant`, `pb.access.delegation`. Keep role approval. | HR lead |
| WS-20 | Who owns each access role and when should they review it? | List · role, abilities, owner, review date, automatic department | Access · `pb.access.profile`, `pb.role.ability` | IT lead |
| WS-21 | Which suppliers and agencies will work with you? | List · service, countries, contact, internal owner, allowed access | Vendors · `pb.vendors.save_vendor` | Procurement |
| WS-22 | Which agreements cover those suppliers? | List · dates, renewal, value, currency and agreement file | Vendors · `pb.vendors.save_agreement` | Procurement |
| WS-23 | Which changes should your company keep a history of? | List · records, details to track, company and whether tracking is on | Audit rules · `biz.audit.rule`. An authorised administrator manages tracking. | Compliance lead |
| WS-24 | Which columns should everyone see when they first open each list? | List · screen, columns, order, width and company | Shared list layout · `pb.list.layout`. Personal views are separate. | Team lead |
| WS-25 | Which payroll shortcuts should appear on each country’s dashboard? | List · country, company, label, short description, icon, order, destination and whether shown | Payroll dashboard · `dashboard.tile.config`. Administrator selects an existing destination. | Payroll lead |

## Company, branding and groups

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| CO-01 | What legal name, tax number and registration number should appear on documents? | List · one row per company | Company · `pb.company.profile.save` | Company administrator |
| CO-02 | What is each company's registered address? | List · both street lines, city, state or province, postcode, country | Company · `pb.company.profile.save` | Company administrator |
| CO-03 | Which phone, email and website should appear under the company name? | List · contact details by company | Company · `pb.company.profile.save` | Company administrator |
| CO-04 | Which logo should appear on your documents? | File · image per company | Company · `pb.company.profile.save` | Company administrator |
| CO-05 | What name, colour, website and logo should people see when the app opens? | List and file · brand name, product name, colour, website, loading image or image address | Branding · `res.config.settings.pb_save_section` (branding). Platform brand level in `pb.tenant` needs you. | Company administrator |
| CO-06 | Which languages do staff need on screen and in documents? | List · language, audience, letters or payslips | No setting for company-wide languages. Individual preferences and translated document templates are separate. | Company administrator |
| CO-07 | Which companies belong to your group and how should their totals be shown? | List · members, reporting currency, exchange-rate policy, financial year start, split pay | Group · `pb.group` | Finance |
| CO-08 | Which dated exchange rates should we use? | List · currency pair, rate, company, start date | Group · `res.currency.rate`. Retain the exchange-rate approval route. | Finance |
| CO-09 | Who may see figures for each company, country or division? | List · person and scope | Group · `pb.group.visibility` | Finance |
| CO-10 | What should each employee group be called in reports? | List · grouping, field, values, units and order | Groups · `pb.grouping`, `pb.grouping.unit`, `pb.grouping.value` | HR lead |

## People, jobs and employee records

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| PE-01 | Which departments do people work in? | List · department and parent department | No department creation setting in the job structure facade. Keep new departments as to-dos. | HR lead |
| PE-02 | Where do people work on each day of the week? | List · sites, weekday defaults, fallback site | People · `hr.work.location`, `res.company.pb_weekday_location_defaults` | HR lead |
| PE-03 | Which jobs and levels exist? | List · title, level, order and family | Job structure · `pb.org.structure.add_job`, `save_job`, `save_level` | HR lead |
| PE-04 | Which cost centre pays for each team? | List · names, codes, company and team | Job structure · `pb.org.structure.save_cost_centre`, `set_team_cost_centre` | Finance |
| PE-05 | Who reports to whom and who handles HR for each team? | List · person, manager, country, team and HR partner | People · `hr.employee.parent_id`, `pb.hrbp.rule`. Organisational changes retain approval. | HR lead |
| PE-06 | Which employee list should we start from? | File · current roster, stable staff numbers, jobs, sites, managers and start dates | Needs you · employee import and Records Desk. An upload alone does not create people. | HR lead |
| PE-07 | Which extra details do you keep for each person or contract? | List · field name in each language, type, choices, required, countries, visible to whom | Form builder · `pb.form.field.meta`, `ir.model.fields` | HR lead |
| PE-08 | Which details may staff see or change on their own page? | List · section, field, order, visibility, editable or approval needed | My Payobook page · `pb.form.layout` and field library | HR lead |
| PE-09 | Which details should appear in lists or be available for pay calculations? | List · field, country, list use, formula use | Field library · `pb.form.field.meta` | HR lead |
| PE-10 | Which documents do you keep and when do they expire? | List · category, who provides it, expiry and reminders if available | Employee documents · `pb.employee.document.category` | HR lead |
| PE-11 | What letters do you send, and in which language? | File · blank offer, contract, certificate, notice and other templates with subject and wording | Documents · `pb.doc.studio.create_blank` and `save`. Use the client's approved wording. | HR lead |
| PE-12 | What should each letter look like and who signs it? | List · layout, page, conditions, country variants, language, signer, filing category | Documents · `pb.letter.template` via Document Studio | HR lead |
| PE-13 | What needs to happen when someone joins, changes jobs or leaves? | List · checklist name, tasks in order, owner, due date relative to event, instructions | People · `pb.journey.template`, `pb.journey.template.step` | HR lead |
| PE-14 | Are any joining or leaving checklists already under way? | File · open tasks, people and due dates | No setting · existing journeys are operational records. Review migration separately. | HR lead |
| PE-15 | What should new joiners bring, and where should they go on day one? | Words · place and items to bring | Joining · `res.company.pb_joining_day_place`, `pb_joining_day_bring` | HR lead |
| PE-16 | Which equipment should a new joiner get? | List · category, item kind, issue on joining, company | Equipment · `pb.asset.category` | HR lead |
| PE-17 | Which contract types and benefits do you use? | List · types, named benefits, units and amounts where applicable | Contracts · `hr.contract.type`, `hr.contract.advantage.template` | HR lead |
| PE-18 | What limits apply to fixed-term contracts? | Rules · country, consecutive contracts, months per contract and overall, break between contracts | Contracts · `pb.contract.rule` | HR lead |
| PE-19 | How long is probation and who reviews it? | Rules · country, months, review lead time, feedback window, peer limits, HR and final reviewer | Probation · `pb.probation.policy` | HR lead |
| PE-20 | What happens if probation is extended? | Rules · grace days and usual extension in months | Probation · `pb.probation.policy` | HR lead |
| PE-21 | How much notice must someone give when leaving? | Rules · country and notice days | Leaving · `pb.notice.policy` | HR lead |
| PE-22 | Which benefit plans are offered and who is covered automatically? | List · kind, provider, country, cover, eligibility and link | Benefits · `pb.benefit.plan` | HR lead |
| PE-23 | How should staff changes from another system be handled? | Rules · event, matching value, action and order | People integration · `pb.zoho.event.rule` | HR lead |
| PE-24 | Which teams or jobs are paused for hiring and why? | List · team or job, reason and start date if known | Job structure · `pb.org.structure.set_pause` | HR lead |
| PE-25 | How should temporary work in another company affect pay? | Rules · home and host company, division, scheme, period, pay split | Group · `pb.work.segment` and `pb.group.split_pay_policy` | Payroll lead |
| PE-26 | Should staff keep a list of their skills, and which skills matter for each job? | Choice and list · enable skills, name the skills and levels for each role | Staff settings · skills feature and job skills. HR maintains the catalogue. | HR lead |

## Workforce, clocks and rostering

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| WF-01 | Which shifts do you run? | List · name, start, end, crosses midnight, unpaid break minutes | Workforce · `pb.workforce.setup.save_shift` | Workforce manager |
| WF-02 | Which days and shifts make up a working week? | List · named week, shifts by day, days off | Workforce · `pb.workforce.setup.save_week` | Workforce manager |
| WF-03 | Which rosters repeat, and where in the cycle does each team start? | List · cycle length, slots, teams, members, start date, holiday working | Workforce · `pb.shift.pattern`, slots, teams and members | Workforce manager |
| WF-04 | Who works each week or pattern, and from when? | List · people, week or pattern, starting date | Workforce · `pb.workforce.setup.assign_week` | Workforce manager |
| WF-05 | Which holidays and company closure days should the calendar show? | List · country, date or range, name, kind | Workforce · `pb.workforce.setup.add_day_off`, `add_suggested`, `confirm_holidays` | Workforce manager |
| WF-06 | When does normal time end and when are breaks taken on each shift? | Rules · normal end, first and second break starts and minutes | Workforce · `pb.workforce.setup.save_rules` and `confirm_rules` | Workforce manager |
| WF-07 | What happens when someone is late? | Rules · from and to minutes, group, missed minutes paid, extra hours deducted | Workforce · `pb.workforce.setup.save_rules` and `confirm_rules` | Workforce manager |
| WF-08 | Which late-arrival rules apply to each person? | List · worker or manager, person and policy | Workforce · `pb.workforce.setup.set_late_rule` | Workforce manager |
| WF-09 | How far before or after a shift may a clock reading count? | Rules · hours before and after, local time zone | Workforce · `pb.workforce.setup.save_rules`, `pb.attendance.policy` | Workforce manager |
| WF-10 | Which hours count as night work and what extra pay applies? | Rules · enabled, start and end by local clock, premium percentage | Workforce · `pb.workforce.setup.save_rules` and `confirm_rules` | Workforce manager |
| WF-11 | What rate applies to overtime on workdays, rest days and public holidays? | Rules · day kind, day or night and rate for each | Workforce · `pb.workforce.setup.save_rules` and `confirm_rules` | Workforce manager |
| WF-12 | How much overtime is allowed in each period? | Rules · company, day, week, fortnight, month, ordinary and special year caps | Workforce · `pb.settings.ot_ceiling_save` | Workforce manager |
| WF-13 | When does overtime start for each group? | Rules · group name, after shift, daily or weekly threshold, minimum normal hours | Overtime rules · `pb.work.rules.save_settings` | Workforce manager |
| WF-14 | Must someone work a minimum extra time, and does the whole time count once they reach it? | Rules · minimum minutes, all time or excess, can a late starter qualify | Overtime rules · `pb.work.rules.save_settings` | Workforce manager |
| WF-15 | Do you count exact minutes or complete blocks of overtime? | Rules · block length and early-leaving allowance by group | Propose the existing Workforce rule through `pb.work.rules.save_settings`. An administrator reviews the rule before applying it. | Workforce manager |
| WF-16 | Which finishing times earn a set amount of overtime? | Rules · shift, from, before, credit until, grace | Overtime rules · `pb.work.rules.save_settings` | Workforce manager |
| WF-17 | When are breaks taken during extra time or early work? | Rules · start, duration, shift or group, whether those hours count | Overtime rules · `pb.work.rules`, extra-time and break rules | Workforce manager |
| WF-18 | Which people have shorter working days or special arrangements? | List · person, start and end, group, required and paid hours, early work limit | Overtime rules · `pb.work.arrangement.save_employee` | Workforce manager |
| WF-19 | How do you count full days and extra hours during probation? | Rules · worker, period, full day hours, overtime hours and required days | Overtime rules · `pb.work.arrangement.save_employee` | Workforce manager |
| WF-20 | Do you want the time clock's extra hours shown as well? | Choice · use the extra-hours rules for attendance | Workforce · `pb.workforce.setup.extra_hours_on` or `extra_hours_off` | Workforce manager |
| WF-21 | Which clocks are at each site and what time zone do they use? | List or file · device type, serial, site, time zone, first day of history | Attendance connectors · `pb.clock.device`, `pb.clock.connector` | Workforce manager |
| WF-22 | How should the office computer send clock readings? | List · source type, group, person identifier, update interval, time zone, publish readings | Attendance connectors · `pb.clock.connector`. Pair devices in the connector screen. | Workforce manager |
| WF-23 | How should repeated taps and long gaps between taps be handled? | Rules · duplicate minutes, maximum span, use device direction, alert email | Attendance connectors · `res.company.pb_clock_double_tap_min`, `pb_clock_max_span_h`, `pb_clock_trust_direction`, `pb_clock_alert_mail` | Workforce manager |
| WF-24 | May people clock in or record project time on their own page? | Choice for each · clock in, record project time | Self-service · `res.config.settings.pb_save_section` (employee_self_service) | Workforce manager |
| WF-25 | Who may correct a missed clock reading or unlock a day? | Path · requester, checker, approver and cover | Approval matrix · correction and unlock routes | Workforce manager |
| WF-26 | How many people and which skills do you need on each shift? | List · shift, job, date or weekday, location, coverage | Roster · `hr.shift.coverage.requirement`, `pb.workforce.demand.plan` | Workforce manager |
| WF-27 | Which limits apply to young workers? | Rules · country, ages, maximum daily and weekly hours, night window, night work or overtime allowed | Compliance · `pb.young.worker.rule` and `pb.young.worker.band` | Workforce manager |
| WF-28 | What other rest or maximum consecutive-day rules must a roster follow? | Rules · group, period, maximum and exceptions | Needs you · check roster engine coverage for each rule. Keep unsupported constraints on the to-do list. | Workforce manager |
| WF-29 | Which days and people should the first published roster cover? | List · people, first week, number of weeks, who receives notices | Workforce · `pb.workforce.setup.go_live_start` and `go_live_finish`. Explicit publishing action. | Workforce manager |
| WF-30 | Should staff see Workforce as one area in the menu? | Choice · grouped navigation | Workforce · `pb.workforce.setup.set_workforce_menu` | Workforce manager |

## Time off

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| LV-01 | Which country leave lists would you like to start from? | List · home country, company and kinds to include | Leave · `pb.leave.setup.starter_apply` | Leave administrator |
| LV-02 | What kinds of leave can people take? | List · kind, names in each language, country, company, enabled | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-03 | Who can request each kind, and which kinds can only HR enter? | Rules · eligibility, country, company, HR-only choice | Leave · `pb.leave.setup.save_kind`; policy exceptions require a matching policy | Leave administrator |
| LV-04 | Do people request whole days, half days or hours? | Choice per kind · unit and whether an allowance is needed | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-05 | How many days does a person get and when are they added? | Rules · days per year, annual, monthly or given by HR, first accrual date | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-06 | How soon after joining can someone start earning leave? | Rules · waiting months per kind | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-07 | Does someone earn more leave after working here longer? | Rules · completed years and extra days in each band | Leave · `pb.leave.setup.save_kind` with service steps | Leave administrator |
| LV-08 | What is the most leave someone can hold or take in advance? | Rules · maximum balance and permission to borrow | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-09 | How many days can someone carry forward, and when do they expire? | Rules · carry cap and months after year end | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-10 | Can someone enter leave after the date, and who needs to be told? | Choice per kind · allow backdating and alert | Leave · `pb.leave.setup.save_kind` | Leave administrator |
| LV-11 | What proof is needed and when must someone supply it? | Rules · attachment, medical proof after how many days, proof for an event | Leave · `pb.leave.setup.save_kind` or approved `pb.leave.policy.edition` | Leave administrator |
| LV-12 | Which days count toward a leave limit? | Rules · calendar or working days, maximum per request and period | Leave policy · `pb.leave.policy.studio.save` and `publish` | Leave administrator |
| LV-13 | How much pay continues during leave and who pays it? | Rules · full, part or unpaid, percentage, employer or external fund and split | Leave · `pb.leave.setup.save_kind`; policy-bound kinds follow the approved edition | Leave administrator |
| LV-14 | Which leave path applies to each kind and division? | Path · steps, people, cover, exceptions and order | Leave · `pb.leave.setup.save_path` and `set_kind_path`. Keep approval-path adoption rules. | Leave administrator |
| LV-15 | Which absences need an extra check? | Rules · long absence and day threshold, unpaid leave, pay run check | Leave · `pb.leave.setup.set_extras` | Leave administrator |
| LV-16 | When does each leave policy begin or end? | List · country, company, version dates and affected kinds | Leave policy · `pb.leave.policy.studio.save`, `publish`, `set_end` | Leave administrator |
| LV-17 | What leave balances should people start with? | File · person, kind, date and opening balance | Needs you · opening allocation or policy opening, checked against prior accruals | Leave administrator |
| LV-18 | Which public holidays do your leave calculations use? | List · country, days off and calendar | Same dated holiday decisions as WF-05 · reuse the answer | Leave administrator |

## Attendance exceptions and pay inputs

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| AT-01 | Should a person's clock time use the rota or the closest matching shift? | Rules · eligible shifts, matching minutes, tie margin | Overtime rules · `pb.work.rules.save_settings` | Timekeeping lead |
| AT-02 | When nobody clocks in, should the day be unpaid or reviewed? | Choice · treatment for an absence | Overtime rules · `pb.work.rules.save_settings` | Timekeeping lead |
| AT-03 | Does being late or absent change an attendance allowance? | Rules · lose a day, lose a month or keep allowance, days used in calculation | Overtime rules · `pb.work.rules.save_settings` | Timekeeping lead |
| AT-04 | If someone works on a holiday, do they keep basic holiday pay as well? | Choice · keep holiday base pay | Overtime rules · `pb.work.rules.save_settings` | Timekeeping lead |
| AT-05 | Which hours should payroll read and may a pay run start with missing approvals? | Choice · approved weeks or recorded hours, block an incomplete run | Settings · `res.config.settings.pb_save_section` (attendance_approvals) | Timekeeping lead |
| AT-06 | What should payroll use for normal days and hours? | Rules · scheduled, attendance-based or fixed number, effective month, inputs to bring across | Formula Studio · `hr.formula.config`, guided scheme settings | Payroll lead |
| AT-07 | When should a late arrival, early departure or missing clock-out be flagged? | Rules · late and early minutes, hours before a missing clock-out is flagged, how lateness is counted | Attendance · `pb.attendance.rule`, by company | Timekeeping lead |
| AT-08 | How far may a day or a week differ from the roster before someone checks it? | Rules · minutes per clock reading and total hours per week | Attendance · `pb.attendance.rule.variance_minutes` and `variance_hours_week` | Timekeeping lead |

## Pay, pay day and deductions

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| PY-01 | Which groups need a different pay scheme? | List · company, country, division, staff group, currency, scheme, effective date | Formula Studio · `hr.formula.config`, scheme assignments and approved changes | Payroll lead |
| PY-02 | When do people get paid? | Choice · last working day, fixed or other supported day rule, day number | Pay calendar · `pb.blueprint.studio.bp_calendar_save`. Free text becomes a draft. | Payroll lead |
| PY-03 | When do payroll changes close and what happens to a late change? | Rules · fixed cut-off, working days before pay day or other cut-off rule, late inputs | Pay calendar · `pb.blueprint.studio.bp_calendar_save` | Payroll lead |
| PY-04 | Which dates, holidays and reminders apply for this payroll month? | List · country, company, month, input cut-off, pay date, reminder days | Pay calendar · `pb.payroll.calendar` and working calendar | Payroll lead |
| PY-05 | Do you pay once a month or in more than one run? | Choice · pay cycle, mid-cycle component and final offset | Formula Studio · `hr.formula.config` | Payroll lead |
| PY-06 | What makes up a person's pay? | List · name, fixed amount or formula, unit, eligibility, source, contract or period | Formula Studio · `pb.formula.studio.add_component` or `pb.blueprint.studio.bp_component_save` | Payroll lead |
| PY-07 | Which allowances do people get and what earns each one? | Rules · job or group, days, hours, amount, cap, tax treatment, start date | Guided payroll · `pb.blueprint.studio.bp_component_save` and scheme approval | Payroll lead |
| PY-08 | What deductions should payroll take and in what order? | Rules · reason, amount or percentage, pay base, limit and timing | Guided payroll · `pb.blueprint.studio.bp_component_save` | Payroll lead |
| PY-09 | Do you pay a bonus or an extra month's salary? | Rules · eligibility, amount, month, part-year treatment and source | Guided payroll · `pb.blueprint.studio.bp_component_save` | Payroll lead |
| PY-10 | How do you pay someone who joins or leaves part way through a period? | Rules · which items, working or calendar days, rounding | Formula Studio · `hr.formula.config` proration settings, company joiner and leaver choice | Payroll lead |
| PY-11 | How should earlier pay changes appear in a later pay run? | Rules · automatic back pay, component, carry-over and approval | Formula Studio · `hr.formula.config` and back-pay route | Payroll lead |
| PY-12 | When should a change in take-home pay be flagged for review? | Choice · percentage or off | Pay run review · `res.config.settings.pb_save_section` (pay_run_review) | Payroll lead |
| PY-13 | Which pay values come from a file, staff records or another system? | List · component, source, column or field, priority, default, required or allowed zero | Formula Studio · `hr.formula.config`, `hr.formula.rule`; use the component and mapping studios | Payroll lead |
| PY-14 | Which employee or pay details should appear on payslips? | List · pay items, order, labels, when to hide, decimal places, language | Payslip Studio · `pb.formula.studio.save_payslip_document`, pay item visibility | Payroll lead |
| PY-15 | What should the payslip look like? | File · blank example, logo, header, footer, sections and totals | Payslip Studio · `pb.formula.studio.save_payslip_document` | Payroll lead |
| PY-16 | Which bank and account identifier should each pay run use? | Choice · bank, country, currency, domestic or other supported identifier | Pay calendar · `pb.blueprint.studio.bp_calendar_save`, bank registry and layout | Treasury |
| PY-17 | What payment file does the bank accept? | File · blank example, format, separator, encoding, header, trailer, date and amount formats, line endings | Bank layouts · `pb.bank.layout.studio.save_layout` | Treasury |
| PY-18 | Which columns does the bank need? | List · heading, source or fixed text, order, width, padding, mandatory values and account checks | Bank layouts · `pb.bank.file.column` via `pb.bank.layout.studio.save_layout` | Treasury |
| PY-19 | Which funds and tax tables apply to each country and scheme? | List · country, effective dates, tax year start, tax table and insurance policy | Statutory · `hr.payroll.tax.table`, `hr.formula.config`. Preserve statutory approval. | Payroll lead |
| PY-20 | What rates, thresholds, exemptions or limits differ from the standard country tables? | Rules · bands, amount or rate, start date, employee and employer shares, basis and supporting document | Guided payroll · `pb.blueprint.studio.bp_tax_save_bands`, `bp_tax_save_values` | Payroll lead |
| PY-21 | Who receives each fund payment and what should the payment say? | List · payee, currency, due day, pay items and reference | Fund payments · `pb.fund.payee` and items. Enter bank details in the protected product screen. | Finance |
| PY-22 | Which employer details and pay totals go on each government return? | List · form, jurisdiction, tax identity, line, pay item, sign and share | Statutory · `pb.gov.form.company`, `pb.gov.form.map` | Finance |
| PY-23 | Which accounts should payroll post to? | List · journal, debit and credit accounts, scheme, when to post | Formula Studio · `hr.formula.config` and `res.company.pb_post_payroll_journal`. Journal approval applies. | Finance |
| PY-24 | Which pay ranges do you use for each job level? | List · job family, level, country, minimum, midpoint, maximum, currency, start date | Pay bands · `pb.pay.bands.save_band` through its approval handling | Payroll lead |
| PY-25 | Do you use grades and pay steps? | List · grade, jobs, band, steps, start date, base rate, amounts, package per grade | Pay scales · `pb.pay.scale`, grade, version, cell and package | Payroll lead |
| PY-26 | What rises are usual for each performance rating and position in the pay band? | Rules · country, rating, band position, recommended percentage | Pay review · `pb.pay.guidance`, `pb.pay.guidance.cell` | Payroll lead |
| PY-27 | What limits apply to pay reviews and which changes need Finance? | Rules · division, budget limit, warning or block, percentage requiring Finance, employee visibility | Pay review · `pb.pay.settings`, `pb.pay.review.limit` | Payroll lead |
| PY-28 | Which components should appear in payroll workbooks and on staff input screens? | List · headings, order, format, editable, required, identity columns | Formula Studio · `hr.formula.rule`, `hr.formula.config`, `pb.payroll.template.layout` | Payroll lead |
| PY-29 | Which items make up final pay when someone leaves? | Rules · outstanding pay, loans, leave, deductions and approval | Formula Studio · `hr.formula.rule` settlement treatment and final settlement route | Payroll lead |
| PY-30 | How is each loan or pay advance repaid? | Rules · amount or number of instalments, first month, final balance on leaving | No company-wide default in the loan record · `pb.loan` stores terms per loan. Scheme deduction uses `hr.formula.config.pb_loan_rule_id`. | Payroll lead |

## Claims, travel and expenses

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| EX-01 | What can a person claim back? | List · expense kind, name, currency and who can use it | Expenses · claimable `product.product` | Finance |
| EX-02 | What is the yearly limit for each kind of expense? | List · year, kind, person or everybody, amount, currency and reason | Claim limits · `pb.expense.allowance` | Finance |
| EX-03 | Can someone claim more than their limit? | Choice · permit or refuse | Expenses · `pb.settings.claims_pay_save` | Finance |
| EX-04 | Above what amount do you require a receipt? | Rules · amount, currency, kind and exceptions | No setting · receipt check has no configurable amount threshold. Keep source for the to-do list. | Finance |
| EX-05 | Which trip costs should people be able to choose? | List · category, order and whether in use | Travel · `pb.trip.expense.category` | Finance |
| EX-06 | How much does a day of travel pay? | List · country, city band, daily rate, currency and pay channel | Travel · `pb.trip.policy` | Finance |
| EX-07 | How are approved claims paid back? | Choice · through payroll or separately | Expenses · `pb.settings.claims_pay_save` | Finance |
| EX-08 | Who approves trips, advances, expense claims and their settlement? | Path per kind · approvers, amounts, cover | Approval matrix · use the separate process questions below | Finance |

## Hiring

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| HI-01 | Who looks after hiring and who covers the recruiter in each country? | List · country, recruiter, lead, stand-in, dates | Hiring · `pb.hiring.country.rule` and recruiter cover approval | Talent acquisition lead |
| HI-02 | What steps does a candidate usually go through? | List · role template, stages in order and who participates | Hiring · `pb.hiring.stage.preset`, `hr.recruitment.stage` | Talent acquisition lead |
| HI-03 | Which interviews does each role normally need? | List · stage, meeting type, minutes, panel role, scorecard | Hiring · `pb.hiring.stage.preset.round` and role studio | Talent acquisition lead |
| HI-04 | What should an interviewer score and what does a good answer look like? | List · criterion, order, description, scorecard and weight if used | Hiring · `pb.hiring.criterion`, `pb.hiring.scorecard` and parts | Talent acquisition lead |
| HI-05 | What do applicants need to tell you? | List · form per role, questions by language, type, order, required answers and choices | Hiring · `pb.hiring.form` and fields | Talent acquisition lead |
| HI-06 | What words should applicants see about your company and your jobs? | File · employer name, introduction, social link, mission, advert and job description templates | Hiring · `res.company` careers profile, `pb.hiring.jd.template` | Talent acquisition lead |
| HI-07 | Where should roles be advertised and who looks after each channel? | List · careers page, referrals, agency or board, countries, contacts, feed and posting rules | Hiring · `pb.hiring.channel`, job boards and approved role publishing | Talent acquisition lead |
| HI-08 | Which candidate details may each person see at each stage? | Rules · role or group, stage, profile, CV, portfolio, answers, expected pay and scorecards | Hiring · `pb.hiring.visibility.policy` | Talent acquisition lead |
| HI-09 | Which checks must finish before someone receives an offer? | List · country, check, required or optional and what counts as complete | Hiring · `pb.hiring.bgv.template` | Talent acquisition lead |
| HI-10 | Which documents must a new joiner send? | List · document, required or optional, instructions and order | Hiring · `pb.hiring.doc.template` | Talent acquisition lead |
| HI-11 | What should the offer say and who signs for the company? | File and list · wording, country, letter template and signer | Hiring · `pb.hiring.cost.profile` and Documents Studio | Talent acquisition lead |
| HI-12 | How do you estimate the total cost of an offer? | Rules · country, scheme, gross input, employer costs, defaults and effective dates | Hiring · `pb.hiring.cost.profile` | Finance |
| HI-13 | Who must be told when an offer or request exceeds budget? | Path · recipient, amount and company | Hiring · `res.company.pb_budget_flag_user_ids`, hiring request and offer routes | Finance |
| HI-14 | Which emails or messages should applicants and interviewers receive? | File · templates, languages, subject, body and recipient | Hiring · `pb.hiring.message.template` | Talent acquisition lead |
| HI-15 | Which hiring tasks or reminders should happen automatically? | Rules · event, delay, stage, team, country, action, recipient, template, once per candidate | Hiring · `pb.hiring.automation.rule` | Talent acquisition lead |
| HI-16 | Which steps should happen between accepting an offer and starting work? | List · task, owner and days before or after the start | Hiring · `pb.hiring.prejoin.template` | Talent acquisition lead |
| HI-17 | How long should applicant details be kept in each country? | Rules · country, months, removal method, approved privacy wording | Hiring · `pb.hiring.retention.rule`, `pb.privacy.notice` | Talent acquisition lead |
| HI-18 | Which calendar, interview, job board or signing services may recruiters use? | List · service, countries, account owner, sending identity and purpose | Hiring · `pb.hiring.connection`. Connect accounts privately in Hiring. | Talent acquisition lead |
| HI-19 | Who may approve a request for a new role? | Path · manager, recruiter and finance checks, including country exceptions | Hiring request route and `res.company.pb_mr_approver_id` | Talent acquisition lead |

## Talent, reviews and recognition

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| TA-01 | When does each goal year run and how long do people have to write their goals? | List · cycle, start, end, halfway date, submission days | Talent · `pb.goal.cycle` | Talent lead |
| TA-02 | Which goals should new goal sheets start with? | List · jobs, teams, title, description, key results, note, order | Talent · `pb.goal.template` | Talent lead |
| TA-03 | Which score ranges mean each rating? | Rules · cycle, band name, minimum and maximum score, meaning | Talent · `pb.goal.band` | Talent lead |
| TA-04 | What should people and managers answer at review time? | List · form title and introduction, skill, question, answer type, options, who answers, required | Reviews · `pb.review.forms.studio_save` and `studio_publish` | Talent lead |
| TA-05 | How much of the review score comes from goals, skills and questions? | Rules · percentage for each part | Reviews · `pb.review.forms.studio_save` | Talent lead |
| TA-06 | When may a person see their manager's review? | Choice · on completion, release or chosen date | Reviews · `pb.review.forms.studio_save` | Talent lead |
| TA-07 | What should a performance improvement plan contain? | List · focus areas, usual length, check-in frequency and coaching prompts | Talent · `pb.pip.template` and lines | Talent lead |
| TA-08 | Which questions should appear in staff surveys? | List · wording, topic, answer type, choices and display order | Voice · `pb.voice.library` and question library | Talent lead |
| TA-09 | Which company values and recognition periods do you use? | List · name, words, order, icon, dates and company | Recognition · `pb.company.value`, `pb.rnr.cycle` | Talent lead |
| TA-10 | Should birthdays and work anniversaries appear on the staff wall? | Choice for each event | Staff wall · `res.company.wall_birthdays` and `wall_anniversaries` | Talent lead |

## Learning

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| LE-01 | Which country course packs apply and who should take each course? | List · country, course, job, department, site, employee type, safety group and contractors | Learning · `pb.training.requirement` | Training lead |
| LE-02 | How can someone meet each training requirement? | Rules · course, test, document, hours or path, matching name, same-company evidence | Learning · `pb.training.requirement` | Training lead |
| LE-03 | How soon is a course due, and when must people renew it? | Rules · due days, repeat months, renewal, grace period, refresher course or hours | Learning · `pb.training.requirement` | Training lead |
| LE-04 | Do any sites need a minimum number of trained people on duty? | Rules · people per qualified holder, minimum team size and audience | Learning · `pb.training.requirement` | Training lead |
| LE-05 | Which courses should new joiners receive on day one? | List · enabled, course, department or job, due days, mark toward probation | Learning · `pb.training.rule`, learning settings day-one switch | Training lead |
| LE-06 | Which courses belong together and in what order? | List · path, steps, due dates, job or department, probation credit | Learning · `pb.training.path` and steps | Training lead |
| LE-07 | Which courses repeat and when should the next group start? | Rules · course, department or job, repeat months, next date and due days | Learning · `pb.training.schedule` | Training lead |
| LE-08 | Who may assign courses and manage attendance or certificates? | List · roles, people, companies and cover | Access · `pb.access.grant` and training roles | Training lead |
| LE-09 | Should people be reminded about unfinished courses? | Rules · reminders on, days late before manager and HR lead are told | Learning · `pb.training.settings_set` · reminders, manager_days, hr_days | Training lead |
| LE-10 | When should people hear that a certificate will expire? | Rules · certificate reminders and renewal window in days | Learning · `pb.training.settings_set` · cert_reminders and renew_before | Training lead |
| LE-11 | How many required courses can be assigned in one morning? | Words · maximum number | Learning · `pb.training.settings_set` · enforce_cap | Training lead |
| LE-12 | Should learners give feedback, and should their manager be asked later? | Rules · learner feedback on, manager follow-up on, days after completion | Learning · `pb.training.settings_set` · feedback_on, followup_on, followup_days | Training lead |
| LE-13 | Who should receive the training report and how often? | Rules · email on, weekly or monthly, recipient list | Learning · `pb.training.settings_set` · report_pack, report_pack_period, report_pack_email | Training lead |
| LE-14 | How much may someone spend on outside training? | List · person or company, year, currency, amount and reason | Learning · `pb.training.allowance` | Training lead |
| LE-15 | Which tests and questions should learners see? | List · topic, questions, answers, required pass evidence | Learning · `pb.training.question.topic`, `slide.question`, `survey.question` | Training lead |
| LE-16 | What learning help should staff see inside Payobook? | Choice · written assistance, tenant-specific lesson preferences | Learn · `learn.companion.settings`, `learn.tenant.override` | Training lead |

## Communications, calendar and workflows

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| CM-01 | Which announcements should be ready to send? | List or file · template name, subject, wording, images, order and company | Home · `pb.hr.comm.template` | HR operations |
| CM-02 | Who writes announcements for each company? | List · person, company and note | Home · `pb.hr.comm.default` | HR operations |
| CM-03 | Who should answer questions from staff? | Choice · HR team queue or named person | Home · `res.config.settings.pb_save_section` (ask_hr) | HR operations |
| CM-04 | Which calendar services may staff connect? | List · Google or Microsoft, enable or pause, owner of the connection | Calendar · `pb.shared.calendar.save_provider_configuration` | IT lead |
| CM-05 | Who needs to connect their own calendar? | List · people and service | Needs you · personal calendar consent in `pb.shared.calendar`. No shared consent. | HR operations |
| CM-06 | Which processes have their own forms and steps? | List · process, trigger, company, version, steps, branch conditions and finish | Workflow Studio · `pb.workflow` and `pb.workflow.version` | HR operations |
| CM-07 | Who handles each step and what happens if it runs late? | Path · role, team, approval, form, waiting time, reminder, escalation, notice and recipient | Workflow Studio · workflow version definition and stage settings | HR operations |
| CM-08 | Which team owns each stage and how long should it take? | Rules · stage order, entry condition, owner, target hours | Workflow Studio · `pb.workflow.stage`, `pb.workflow.notice` | HR operations |
| CM-09 | Which conduct issues and letters should managers use? | List · reason, country guidance, steps and letter wording | Conduct · `pb.conduct.reason`, `pb.conduct.country.note`, `pb.conduct.letter.template` | HR operations |
| CM-10 | Which policy documents may staff read? | File · title, sections, company, publication date and audience | Company policies · `pb.policy.document` and sections | HR operations |

## Connected systems, reports and planning

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| IN-01 | Which systems send information to Payobook or receive it back? | List · system, company, country, directions, account owner and what is sent | Integrations · `hr.integration.connector`. Keep credentials in the connection screen. | IT lead |
| IN-02 | When should each connection run? | Rules · automatic pull or write-back, interval, frequency, weekday or month day, local time | Integrations · `hr.integration.connector`. Preserve mapping and sync approvals. | IT lead |
| IN-03 | Where in each file or system do the records come from? | List · endpoint, data type, sheet, header row, first data row, stable person key | Integrations · `hr.integration.endpoint`, fields and connector | IT lead |
| IN-04 | How should we match and convert each incoming value? | List · source field, destination, date and number formats, lookup, fallback and transformation | Mapping Studio · `hr.integration.field.mapping`, `hr.api.transformation.rule` | IT lead |
| IN-05 | What happens when two sources provide the same pay value? | Rules · priority, missing values, acceptable zeros, approval for exceptions | Formula Studio · `hr.formula.config.source_priority`, `hr.formula.rule` | IT lead |
| IN-06 | Which columns should import and update sheets use? | File · empty template, person identifier, sheet and headings, order, required and optional columns | Records and Updates · `pb.updates.layout`, `pb.excel.layout`, payroll workbook layout | Payroll lead |
| IN-07 | May routine changes from the staff details sheet take effect straight away? | Choice · permitted details or review through normal route | Records · `res.company.pb_records_sheet_details_now` | HR lead |
| IN-08 | Which reports should be ready to open? | List · subject, measures, columns, filters, grouping, sorting, visibility and owner | Insights · `pb.report.definition` | IT lead |
| IN-09 | Who should receive each report, how often, and in what format? | Rules · recipients, weekday or month day, shared view, PDF layout | Insights · `pb.explorer.schedule`, `pb.report.pdf.look` | IT lead |
| IN-10 | Which payroll changes deserve an alert and who receives it? | Rules · variance threshold, detect unusual changes, generate reports, email notifications | Analytics · `payroll.analytics.settings` | Payroll lead |
| IN-11 | Which staffing needs and skills should planning track? | List · roles, capabilities, locations, skills, people needed, dates and pay assumptions | Workforce planning · `pb.workforce.capability`, `pb.workforce.role`, demand plans | Operations lead |
| IN-12 | What should planners assume for pay, overtime, hiring and turnover? | Rules · regional and company assumptions, workdays, allowances, premiums, growth, hiring and leaving costs, tax ladder | Planning · `pb.decision.ruleset` and `pb.decision.assumptions` | Finance |
| IN-13 | What limits should a plan check before approval? | Rules · team or grade, threshold or amount, warning or block, approval steps | Planning · `wfp.budget.guardrail`, `wfp.approval.step` | Finance |
| IN-14 | Which pay rises should planners model? | Rules · rating and position bands, increases, affected teams, grades, salary limits, tenure and probation | Planning · `wfp.merit.matrix`, `wfp.increase.rule` | Finance |
| IN-15 | Which accounting, payroll and bank layouts do you need to export? | File · blank layout, required totals, reference, currency and timing | Mapping, bank layout and report studios · reuse PY-17, PY-18, PY-23 and IN-08 | Finance |
| IN-16 | Is there anything about how you work that we did not ask? | Own words or file · policy, exception, example and usual owner | No setting until a person matches a supported target. Preserve the original source. | Main contact |

## Approval rules shared by all areas

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| AR-01 | Who can approve each request, and in what order? | Path per request below · manager, manager's manager, role, team or named person | Approval matrix · `pb.approval.matrix.create_workflow`, `save_draft`, `publish` | Process owner |
| AR-02 | Which steps apply only above an amount or for a certain group? | Rules · amount, currency, condition, tiers, scope and order | Approval matrix · workflow version definition | Process owner |
| AR-03 | Who holds each approval role and who is their backup? | List · company, scope, role, holder and cover | Approval matrix · `pb.approval.matrix.set_responsibility` | Process owner |
| AR-04 | Who may stand in, and for which dates and decisions? | List · delegator, deputy, scope and dates | Approval matrix · `pb.approval.matrix.set_delegation` | Process owner |
| AR-05 | Which route applies to each pay scheme, company or division? | List · process, scope, active route or explicitly no approval | Approval matrix · `pb.approval.matrix.set_scheme_binding` and process-specific facade | Process owner |
| AR-06 | Which steps may be skipped, need several people, or must go to somebody else? | Rules · when, who can decide, conflicts, coverage and escalation | Approval matrix · workflow version definition. Keep unsupported conditions for review. | Process owner |

## Staff services and original application settings

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| NS-01 | How should the company tell whether someone is at work? | Rules · sign-in, attendance, email activity, minimum email activity, permitted office network ranges | Staff settings · `res.config.settings` presence controls | HR operations |
| NS-02 | How early should HR hear that a contract or work permit will expire? | Rules · separate notice periods in days | Staff settings · `contract_expiration_notice_period`, `work_permit_expiration_notice_period` | HR operations |
| NS-03 | Which working-hours calendar is the usual one for the company? | List · days, times, hours, time zone and holiday calendar | Staff settings · `resource.calendar`, `res.company.resource_calendar_id` | HR operations |
| NS-04 | How should staff identify themselves at a shared clock? | Choice · kiosk method, barcode source, PIN, confirmation display time and office clock location | Attendance settings · `attendance_kiosk_mode`, barcode, PIN and delay | HR operations |
| NS-05 | May people clock in from the top bar, and should their location be recorded? | Choice for each · clock from app and record device or location | Attendance settings · `attendance_from_systray`, `attendance_device_tracking` | HR operations |
| NS-06 | Should the system clock someone out after their expected finish? | Rules · automatic clock-out, extra time allowed, track absences | Attendance settings · `auto_check_out`, `auto_check_out_tolerance`, `absence_management` | HR operations |
| NS-07 | How many extra or missing minutes may be ignored on the ordinary time clock? | Rules · company and employee tolerance, show extra hours, who validates | Attendance settings · `overtime_company_threshold`, `overtime_employee_threshold`, display and validation. Distinct from WF-15. | HR operations |
| NS-08 | How should people record time on projects and who should receive reminders? | Rules · hours or days, entry method, staff and manager reminders, include time off | Timesheet settings · `res.config.settings` project time, encoding and reminder controls | HR operations |
| NS-09 | May people send claims by email or use a company expense card? | Choice · email alias and domain, receipt reading, company card, pay with salary | Expense settings · `res.config.settings` expense mail gateway and available features | Finance |
| NS-10 | Which journal and payment methods should staff claims use? | List · journal and permitted payment methods | Expense settings · `expense_journal_id`, `company_expense_allowed_payment_method_line_ids` | Finance |
| NS-11 | Should your careers page post openings, send interview surveys or read CVs? | Choice for each · posting, interviews, CV reading | Recruitment settings · `res.config.settings` features. Needs you for a module change. | Recruitment |
| NS-12 | Should payroll accept spreadsheet inputs and post accounting entries? | Choice for each · spreadsheet and entries | Payroll settings · `payroll_from_spreadsheet`, payroll accounting feature | Payroll lead |
| NS-13 | Who may receive an invitation, reset a password or sign in with an extra verification code? | Rules · invitation-only, reset link, extra sign-in check and who needs it | Account settings · `auth_signup_uninvited`, `auth_signup_reset_password`, `auth_totp_enforce`, `auth_totp_policy` | IT lead |
| NS-14 | Which account and email domain should send and receive work messages? | List · alias domain, hosted or own email, Google or Microsoft, template editing rights, two email colours | Mail settings · `res.config.settings` alias domain, outgoing email and templates | IT lead |
| NS-15 | Which identity service, company app name and document layout should people use? | List · sign-in provider, directory, app name, layout and language | General settings · approved account integrations, `web_app_name`, `external_report_layout_id` | IT lead |
| NS-16 | Which public site should show jobs or courses, and in which languages? | List · site name, domain, company, favicon, languages, default language, shared accounts | Website settings · `website` and `res.config.settings`. A website language is separate from a company-wide language. | Communications |
| NS-17 | Which notices and pictures should visitors see, and may the site use analytics? | List · cookie notice, block third-party sites, share image, search and analytics services | Website settings · website privacy, search and analytics controls. IT connects each service privately. | Communications |
| NS-18 | Which learning features do you use on the public site? | Choice per feature · tests and certificates, paid courses, mailings, discussions, slide hosting | Learning site · `res.config.settings` website_slides features. Changes to installed features need an administrator. | Training lead |
| NS-19 | Which currencies, accounting country and local accounts does payroll need? | List · currency, other currencies, exchange journals and gain or loss accounts, transfer and suspense accounts | Finance settings · `res.config.settings` and `res.company` accounting defaults | Finance |
| NS-20 | Which tax calculations, payment formats and reporting controls affect payroll and expenses? | Rules · fiscal country, tax defaults, rounding, cash basis, analytical accounts, payment formats, audit trail | Finance settings · accounting and payment controls. Finance confirms each decision. | Finance |
| NS-21 | Which people should receive scheduled summary emails and which figures should they see? | List · report template, recipients, frequency and figures | Summary email · `digest.digest`, `res.config.settings.digest_emails` | Finance |
| NS-22 | May staff exchange documents, use live chat or join calls through another service? | List · allowed services, translation, calling provider, ownership and account setup | General and Mail settings · `res.config.settings` for enabled services. IT handles keys outside the questionnaire. | IT lead |
| NS-23 | How should your public job or course forms check that a visitor is a person? | Choice · verification service, threshold and responsible person | Website settings · reCAPTCHA or Turnstile. IT connects the service privately. | IT lead |
| NS-24 | Which address, location and picture services should staff use? | List · look up companies or street addresses, find locations, select stock photos, service owner | General settings · address completion, location provider and image library. IT enters credentials privately. | IT lead |
| NS-25 | What should happen when someone records time off on a project timesheet? | Choice · internal project and time-off task | Timesheet settings · `internal_project_id` and `leave_timesheet_task_id` | Project lead |
| NS-26 | May external users connect their own tools to their portal accounts? | Choice · yes or no for ordinary portal accounts | Portal settings · `portal_allow_api_keys`. Onboarding accounts stay restricted. | IT lead |
| NS-27 | Should staff be able to import records, send text messages or use the mail add-in? | Choice for each · allowed tools, who uses them and who manages each service | General settings · import, SMS and mail plug-in. Administrator checks availability and access. | IT lead |
| NS-28 | How should the jobs or courses site deliver large pictures and files? | List · whether to use a delivery service, its address, which files it serves | Website settings · content delivery settings. Site owner enters the service details. | IT lead |
| NS-29 | Who should set up payments for courses that people buy? | List · payment provider, currencies and responsible person | Website payment settings · provider onboarding in the original protected screen. | Finance |
| NS-30 | Should a payroll company also prepare accounting entries for another company in the group? | Choice · companies, transactions and finance owner | General settings · intercompany transactions feature. Finance confirms the accounting setup. | Finance |
| NS-31 | Should people see an animation when they finish an action? | Choice · on or off | General settings · `show_effect` | Company administrator |

## More choices inside the setup screens

| ID | Question | Answer | Destination and handling | Usually knows |
|---|---|---|---|---|
| OP-01 | How long should a recruiter wait before chasing a job description or an open role? | Rules · days before each reminder, stalled days and who receives it | Hiring · `pb_hiring/models/hiring_common.py` reminder and stalled settings | Recruitment |
| OP-02 | Who may move an applicant, share interview notes or finish an interview without all scores? | Rules · line managers, note sharing, lock and advisory sign-off | Hiring · hiring_common line manager, interview lock, note sharing and sign-off choices | Recruitment |
| OP-03 | When do interview reminders, feedback chasers and urgent notices go out? | Rules · interview length, phone minutes, feedback deadline, urgent hours, repeat interval, stop date, cap and alert to lead | Hiring · hiring_common reminders and `pb.hiring.automation.rule` | Recruitment |
| OP-04 | Which recruiting messages go to candidates, referrers, managers and agencies? | Rules · sender, referrals, job posts, phone follow-up, offers, closing messages and staff notices | Hiring · hiring_common notification, platform mail, candidate mail and referral switches | Recruitment |
| OP-05 | When should joiners be asked for documents and when should a contract be prepared? | Rules · trigger, due days, reminder days, joining reminder and create-contract choice | Hiring · hiring_common document, offer and joining settings | Recruitment |
| OP-06 | How soon should an unanswered joining question be passed on? | Rules · delay and person to contact | Hiring · hiring_common ask escalation days | Recruitment |
| OP-07 | When may an agency submit someone who applied before? | Rules · waiting months, channel and ownership | Hiring · agency cooling months and `pb.hiring.channel` | Recruitment |
| OP-08 | Should managers be able to pause hiring across the company? | Rules · pause, owner and reason | Hiring · company hiring pause through the organisation screen | HR lead |
| OP-09 | Should someone receive a completion email, and what happens after a failed course test? | Choice per event · completion mail and re-enrolment treatment | Learning · training_common completion_mail and unenrol_on_failed_test | Training lead |
| OP-10 | What is the usual course deadline and when do managers hear about expiring certificates? | Rules · days until due and days before expiry | Learning · training_common default_due_days and cert_manager_days | Training lead |
| OP-11 | May someone claim more than their training allowance? | Choice · policy for excess costs | Learning · training_common claim_over_allowance and training-claim route | Training lead |
| OP-12 | Should course pages be available only to staff? | Choice · staff only or public if supported | Learning · training_common stock_pages_internal_only | Training lead |
| OP-13 | What work schedule and cost limit apply to each team each week? | List · department, week and budget | Roster · `pb.schedule.budget` | Operations lead |
| OP-14 | Must office clocks use an encrypted connection? | Choice · secure transport, or a documented device exception | Clock settings · `res.company.pb_clock_allow_plain`. IT reviews any exception. | IT lead |
| OP-15 | Which device code belongs to each person? | List · device code and staff number, or approved mapping file | Attendance · clock lens assign_code or matching review | Timekeeping lead |
| OP-16 | May a bank payment go into an account in another person's name? | Choice · leave it out or include it for supported payment lists | Bank layouts · `pb.bank.layout.studio.set_other_name_policy` | Treasury |
| OP-17 | Which insurance contributions apply, on which pay base, and up to what ceiling? | Rules · fund, employer and employee rates, ceiling, pay basis, cost inclusion and dates | Country scheme · `vietnam.insurance.policy` or country's rate tables. Preserve statutory approval. | Payroll lead |
| OP-18 | Which workers are exempt from each fund, and for how long? | Rules · foreign staff, location without a fund, waiver period and effective dates | Country scheme · `vietnam.insurance.policy` and relevant country pack | Payroll lead |
| OP-19 | What deductions and tax bands should this tax year use? | Rules · personal and dependant deductions, insurance exemption, band start/end, rate, effective year | Country tax tables · `vietnam.tax.table`, `hr.payroll.tax.table`, `hr.payroll.tax.parameter` | Payroll lead |
| OP-20 | How should a mapped pay amount be calculated from several source rows? | Rules · filter, date or period, grouping, calculation, default and source priority | Mapping Studio · `hr.api.transformation.rule`. Client supplies the rule in words. | Payroll lead |
| OP-21 | Which trial payslips should be used to confirm a scheme? | File · invented or authorised examples, expected amounts, pay period and boundary cases | Guided scheme · `pb.blueprint.studio` sample inputs and confirmed expected results | Payroll lead |
| OP-22 | Which changes need a new contract, and which pay items appear on the contract? | Rules · items, frequency and effective date | Formula Studio · `hr.formula.rule` contract flags, period and settlement roles | HR lead |
| OP-23 | How should a workbook look when your payroll team opens it? | List · column order and width, fixed columns, row height, number formats, logo, grid and formula bar | Formula Studio · `hr.formula.config` and `hr.formula.rule` display settings | Payroll lead |
| OP-24 | What evidence will you use to check attendance, rosters, payroll, time off, claims and approvals? | Choice per area · past data or cases from your rules, period and person signing | No setting · check evidence and sign-off belong to the engagement | Main contact |

## One approval path per request kind

Each answer is an **approval path** with the steps, people, conditions and amount limits in AR-01–06. Each destination is the existing approval matrix for the process key shown. Only offer processes available in the selected company and areas. For leave kinds on the newer leave paths, use LV-14. Platform actions belong with the platform administrator.

| ID | Question | Process key | Usually knows |
|---|---|---|---|
| AP-01 | Who should sign off on records received from another system? | `arrivals` | Payroll lead |
| AP-02 | Who should sign off on requests for equipment? | `assets` | HR lead |
| AP-03 | Who should sign off on awards and recognition? | `awards` | HR lead |
| AP-04 | Who should sign off on back pay for past months? | `backpay` | Payroll lead |
| AP-05 | Who should sign off on pay bands and guidance? | `bands` | Finance |
| AP-06 | Who should sign off on a change to bank details? | `bankchange` | HR lead |
| AP-07 | Who should sign off on creating a bank payment file? | `bankfile` | Finance |
| AP-08 | Who should sign off on salary and contract changes? | `contract` | HR lead |
| AP-09 | Who should sign off on attendance corrections? | `correction` | Workforce manager |
| AP-10 | Who should sign off on example data on a real account? | `demo` | Platform administrator |
| AP-11 | Who should sign off on expense claims? | `expense` | Finance |
| AP-12 | Who should sign off on extending a contract? | `extension` | HR lead |
| AP-13 | Who should sign off on government filings? | `filing` | Payroll lead |
| AP-14 | Who should sign off on someone's final pay? | `fnf` | Payroll lead |
| AP-15 | Who should sign off on fund and tax payments? | `fundpay` | Finance |
| AP-16 | Who should sign off on exchange rates and budgets? | `fx` | Finance |
| AP-17 | Who should sign off on a request that has no route of its own? | `generic` | Platform administrator |
| AP-18 | Who should sign off on changing a goal? | `goal_change` | HR lead |
| AP-19 | Who should sign off on a new goal sheet? | `goal_set` | HR lead |
| AP-20 | Who should sign off on recruiter cover? | `hiring_cover` | Recruitment |
| AP-21 | Who should sign off on a job description? | `hiring_jd` | Recruitment |
| AP-22 | Who should sign off on a job offer? | `hiring_offer` | Recruitment |
| AP-23 | Who should sign off on opening a new role? | `hiring_request` | Recruitment |
| AP-24 | Who should sign off on a staff announcement? | `hr_comm_post` | HR lead |
| AP-25 | Who should sign off on job changes? | `jobchange` | HR lead |
| AP-26 | Who should sign off on payroll journal and funding? | `journal` | Finance |
| AP-27 | Who should sign off on leave? | `leave` | Workforce manager |
| AP-28 | Who should sign off on letters to people? | `letters` | HR lead |
| AP-29 | Who should sign off on bringing past pay records into Payobook? | `loads` | Payroll lead |
| AP-30 | Who should sign off on loans and salary advances? | `loan` | Finance |
| AP-31 | Who should sign off on changes to how connected systems match and send data? | `mappings` | Platform administrator |
| AP-32 | Who should sign off on employee record changes? | `master` | HR lead |
| AP-33 | Who should sign off on salary certificates? | `me_certificate` | HR lead |
| AP-34 | Who should sign off on a change someone makes to their own details? | `me_details` | HR lead |
| AP-35 | Who should sign off on closing or reopening a payroll month? | `month` | Payroll lead |
| AP-36 | Who should sign off on a new hire and their first contract? | `newhire` | HR lead |
| AP-37 | Who should sign off on org chart changes? | `orgplan` | HR lead |
| AP-38 | Who should sign off on overtime? | `overtime` | Workforce manager |
| AP-39 | Who should sign off on a change to someone's pay? | `paychange` | Payroll lead |
| AP-40 | Who should sign off on a pay review? | `payreview` | Finance |
| AP-41 | Who should sign off on a pay run? | `payrun` | Payroll lead |
| AP-42 | Who should sign off on sending payslips to staff? | `payslips` | Payroll lead |
| AP-43 | Who should sign off on recognition? | `recognition` | HR lead |
| AP-44 | Who should sign off on changing several staff records together? | `records` | HR lead |
| AP-45 | Who should sign off on bank details from Records and Updates? | `records_bank` | HR lead |
| AP-46 | Who should sign off on releasing payments? | `release` | Finance |
| AP-47 | Who should sign off on reopening an approved pay run? | `reopen` | Payroll lead |
| AP-48 | Who should sign off on resignations and contract extensions? | `resign` | HR lead |
| AP-49 | Who should sign off on corrections to past pay and amounts carried forward? | `retro` | Payroll lead |
| AP-50 | Who should sign off on giving someone access or handing access over? | `roles` | Platform administrator |
| AP-51 | Who should sign off on pay entries for one run only? | `runonly` | Payroll lead |
| AP-52 | Who should sign off on pay scale rises? | `scaleraise` | Finance |
| AP-53 | Who should sign off on a change to a pay scheme? | `scheme` | Payroll lead |
| AP-54 | Who should sign off on assigning people to pay schemes? | `schememap` | Payroll lead |
| AP-55 | Who should sign off on statutory rates and tax tables? | `statutory` | Payroll lead |
| AP-56 | Who should sign off on support access? | `support` | Platform administrator |
| AP-57 | Who should sign off on suspending a workspace, closing it or changing its plan? | `tenant` | Platform administrator |
| AP-58 | Who should sign off on a weekly timesheet? | `timesheet` | Workforce manager |
| AP-59 | Who should sign off on a claim for training costs? | `training_claim` | Training lead |
| AP-60 | Who should sign off on more time on a course? | `training_delay` | Training lead |
| AP-61 | Who should sign off on a course request? | `training_request` | Training lead |
| AP-62 | Who should sign off on business trips? | `trip` | Finance |
| AP-63 | Who should sign off on trip cash advance settlements? | `tripadvance` | Finance |
| AP-64 | Who should sign off on unlocking a day of attendance? | `unlock` | Workforce manager |
| AP-65 | Who should sign off on the outcome of probation or a growth plan? | `verdict` | HR lead |

## Settings page coverage

Each reference below comes from the main catalogue or a menu setting. An optional menu returns its cards to the main catalogue when absent. Shared references use the same answers.

| Product step reference | Bank entries |
|---|---|
| `glance` | Read-only overview |
| `work_overtime/work_rules` | WF-13–19 and AT-01–04 |
| `org` | WS-01–06, CO-01–03 |
| `company` | CO-01–04 |
| `payai_providers` | WS-15 |
| `group` | CO-07–10 |
| `nav` | WS-18 |
| `vendors` | WS-21–22 |
| `access` | WS-19–20, AR-03–04 |
| `formula` | PY-01–29 |
| `attendance_approvals` | AT-05 |
| `pay_run_review` | PY-12 |
| `approvals` | AR-01–06 and process table |
| `workflow_studio` | CM-06–08 |
| `integrations` | IN-01–07 |
| `zoho_sso` | WS-08–09 |
| `email` | WS-10–12 |
| `guided_setup` | PY-01–29, AT-06 |
| `about` | WS-04–05 and WS-13. Plan usage and release notes are read-only. |
| `branding` | CO-04–06 |
| `form_builder` | PE-07–09 |
| `payai_can_act` | WS-16 |
| `demo_data` | WS-14 |
| `native_apps` | NS-01–31 and the installed application scope below |
| `hiring` | HI-01–19 |
| `announcements` | CM-01–02 |
| `attendance_calculation` | WF-01–30, AT-01–06 |
| `learning` | LE-01–16 |
| `announcements/comm_templates` | CM-01 |
| `announcements/comm_responsibles` | CM-02 |
| `ask_hr/ask_hr` | CM-03 |
| `connections` | CM-05 |
| `calendars/calendars` | CM-04 |
| `bank_layouts/bank_layouts` | PY-16–18 |
| `statutory/statutory` | PY-19–22 |
| `pb_org_structure.action_pb_org_jobs` | PE-03–04, PE-24 |
| `pb_pay_scales.action_pb_pay_scales` | PY-25 |
| `pb_pay.action_pb_pay_band` | PY-24 |
| `documents/doc_studio` | PE-11–12 |
| `pb_lifecycle.action_journey_template` | PE-13 |
| `journeys/journeys` | PE-14 |
| `hiring/hiring_setup` | HI-02–03, HI-06–08, HI-14–18 |
| `hiring/hiring_forms` | HI-05 |
| `hiring/hiring_rules` | HI-01 |
| `hiring/hiring_criteria` | HI-04 |
| `hiring/hiring_bgv_lines` | HI-09 |
| `hiring/hiring_doc_lines` | HI-10 |
| `workforce_workspace/setup` | WF-01–30 |
| `leave_kinds/leave_kinds` | LV-01–18 |
| `attendance_connectors/attendance_connectors` | WF-21–23 |
| `employee_self_service/employee_self_service` | WF-24 |
| `pb_hr_workforce.action_pb_ot_ceiling` | WF-12 |
| `attendance_calculation/policies` | WF-06–11 |
| `attendance_calculation/employees` | WF-08 |
| `attendance_calculation/rosters` | WF-04, WF-26–29 |
| `attendance_calculation/patterns` | WF-03 |
| `attendance_calculation/calendars` | WF-02, WF-05, NS-03 |
| `pb_business_trip.action_pb_trip_policy` | EX-06 |
| `pb_business_trip.action_pb_trip_expense_category` | EX-05 |
| `pb_expense_allowance.action_pb_expense_allowance` | EX-02–03 |
| `pb_expense_payroll.action_pb_expense_pay_setup` | EX-07 |
| `report_builder` | IN-08–10 |
| `pb_young_worker.action_pb_young_worker_rule` | WF-27 |
| `pb_goals.action_pb_goal_cycle` | TA-01, TA-03 |
| `pb_goals.action_pb_goal_template` | TA-02 |
| `reviews/review_forms` | TA-04–06 |
| `voice/voice_library` | TA-08 |
| `learning/country_packs` | LE-01–04 |
| `learning/day_one` | LE-05–06 |
| `learning/reminders` | LE-09–11 |
| `learning/feedback` | LE-12 |
| `learning/report_pack` | LE-13 |

## What counts toward coverage

The main catalogue, the menu registrations and the Settings shortcuts feed the same index. Calendar connections and report definitions also come from menu lenses. The Workforce takeover replaces some older attendance cards. Both routes are in the register. The original application settings were checked against the server's own installed addon sources as well as the public checkout. Installation counts on the five active databases were 329, 323, 323, 326 and 324 in deployment order.

| Installed application surface | Handling in Plan |
|---|---|
| Personnel, attendance, time off, recruitment, expenses, timesheets, calendar, payroll, projects | Staff-facing configuration is in NS, WF, LV, HI, EX, CM and PY. Project stages and time entry apply when staff record project work. |
| Accounts, purchasing and payments | Ask about payroll journals, expense payment methods, bank and tax settings. Customer invoice terms, sales discounts, credit limits, sales receipts, shipping terms, postal invoicing, product weights and volumes serve a separate sales or purchasing implementation. |
| Website, payments and learning site | Ask about the careers and course sites the client uses, account access, language, certificates, privacy and payment services for paid courses. Site analytics accounts are connected by the site owner. |
| Identity, multi-factor sign-in, mail, activity summaries and general settings | Workspace, brand, communication, sender, account and access questions above. Technical connection details are completed in the original protected screens. |
| Sales leads and lead enrichment | Sales-team lead scoring, routing and commercial tracking belong to the sales implementation. The onboarding questionnaire collects hiring and HR workflow requirements. |
| Platform administration | Plan, feature availability, domain, branding level, billing contact, trial, administrator and support approval are WS/CO decisions. Platform pricing catalogues, deployment rollouts, monitoring, retention, backup schedules, diagnostic switches, connection keys and background processing limits stay with operations. |
| Everyday records | A payroll run, a person's course result, a particular claim, a loan instalment, a published roster and an open workflow case are records. Ask about the governing rule and, separately, opening data. |
| Personal preferences | Calendar consent, individual language, saved searches, personal list layouts and notification subscriptions belong to the individual. Shared layouts, course reminders and the company sender belong in the plan. |
| Retired or duplicate doors | Salary Structures, Payroll defaults, the approval inbox and survey action plans are retired Settings cards. Their active configuration lives in the scheme studio, approval matrix and survey library. Operational inbox actions have no setting. |
| Record history and generated values | Release notes, usage, counts, calculated totals, validation messages, sent-mail logs, generated tokens and audit dates have no client-entered setting. |

### Original settings controls

Each row below lists fields found in installed settings views and the question that collects the decision. Some rows give the reason a control belongs elsewhere. Connection keys and passwords are entered only in the service’s protected screen. The names here identify controls for the implementation team.

| Module | Question or handling | Controls |
|---|---|---|
| `account` | NS-19 | `account_fiscal_country_id`, `account_journal_suspense_account_id`, `chart_template`, `currency_exchange_journal_id`, `currency_id`, `expense_currency_exchange_account_id`, `group_multi_currency`, `income_currency_exchange_account_id`, `module_currency_rate_live`, `transfer_account_id` |
| `account` | NS-20 | `account_cash_basis_base_account_id`, `account_price_include`, `account_storno`, `group_analytic_accounting`, `module_account_bank_statement_import_qif`, `module_account_batch_payment`, `module_account_budget`, `module_account_check_printing`, `module_account_extract`, `module_account_iso20022`, `module_account_reports`, `purchase_tax_id`, `restrictive_audit_trail`, `sale_tax_id`, `tax_calculation_rounding_method`, `tax_cash_basis_journal_id`, `tax_exigibility` |
| `account` | Read-only context · finance screen | `country_code`, `has_accounting_entries`, `has_chart_of_accounts`, `is_account_peppol_eligible`, `preview_ready` |
| `account` | Outside payroll onboarding · commercial invoices, collections, product sales and supplier billing | `account_default_credit_limit`, `account_discount_expense_allocation_id`, `account_discount_income_allocation_id`, `account_journal_early_pay_discount_gain_account_id`, `account_journal_early_pay_discount_loss_account_id`, `account_use_credit_limit`, `autopost_bills`, `display_invoice_amount_total_words`, `display_invoice_tax_company_currency`, `expense_account_id`, `group_cash_rounding`, `group_sale_delivery_address`, `group_uom`, `income_account_id`, `incoterm_id`, `invoice_terms`, `link_qr_code`, `module_account_intrastat`, `module_account_payment`, `module_account_peppol`, `module_account_sepa_direct_debit`, `module_product_margin`, `module_snailmail_account`, `qr_code`, `quick_edit_mode`, `show_sale_receipts`, `terms_type`, `use_invoice_terms` |
| `auth_signup` | NS-13 | `auth_signup_reset_password`, `auth_signup_uninvited` |
| `auth_totp_mail` | NS-13 | `auth_totp_enforce`, `auth_totp_policy` |
| `base_geolocalize` | NS-24 | `geoloc_provider_googlemap_key`, `geoloc_provider_id`, `geoloc_provider_techname` |
| `base_setup` | CO-01 | `company_id`, `company_informations`, `company_name` |
| `base_setup` | NS-15 | `external_report_layout_id`, `module_auth_ldap`, `module_auth_oauth`, `web_app_name` |
| `base_setup` | NS-30 | `module_account_inter_company_rules` |
| `base_setup` | NS-24 | `module_base_geolocalize`, `module_google_address_autocomplete`, `module_partner_autocomplete`, `module_web_unsplash` |
| `base_setup` | NS-23 | `module_google_recaptcha`, `module_website_cf_turnstile` |
| `base_setup` | NS-27 | `module_base_import`, `module_mail_plugin`, `module_sms` |
| `base_setup` | NS-31 | `show_effect` |
| `base_setup` | Operations · diagnostic switch | `profiling_enabled_until` |
| `base_setup` | Read-only context · company, user and language counts | `active_user_count`, `company_count`, `is_root_company`, `language_count` |
| `biz_debrand` | CO-05 | `biz_debrand_brand_name`, `biz_debrand_brand_website`, `biz_debrand_loader_logo`, `biz_debrand_loader_logo_url`, `biz_debrand_product_name`, `biz_debrand_theme_color` |
| `calendar` | CM-04 | `module_google_calendar`, `module_microsoft_calendar` |
| `crm` | Outside payroll onboarding · sales opportunities and lead assignment | `crm_auto_assignment_action`, `crm_auto_assignment_interval_number`, `crm_auto_assignment_interval_type`, `crm_auto_assignment_run_datetime`, `crm_use_auto_assignment`, `group_use_lead`, `group_use_recurring_revenues`, `is_membership_multi`, `lead_enrich_auto`, `module_crm_iap_enrich`, `module_crm_iap_mine`, `module_partnership`, `module_website_crm_iap_reveal`, `predictive_lead_scoring_field_labels`, `predictive_lead_scoring_fields_str`, `predictive_lead_scoring_start_date`, `predictive_lead_scoring_start_date_str` |
| `digest` | NS-21 | `digest_emails`, `digest_id` |
| `google_calendar` | CM-04 | `cal_client_id`, `cal_client_secret`, `cal_sync_paused` |
| `google_gmail` | WS-11 | `google_gmail_client_identifier`, `google_gmail_client_secret` |
| `google_recaptcha` | NS-23 | `enable_recaptcha`, `recaptcha_min_score`, `recaptcha_private_key`, `recaptcha_public_key` |
| `hr` | NS-01 | `hr_presence_control_email`, `hr_presence_control_email_amount`, `hr_presence_control_ip`, `hr_presence_control_ip_list`, `hr_presence_control_login`, `module_hr_attendance`, `module_hr_presence` |
| `hr` | NS-03 | `resource_calendar_id` |
| `hr` | NS-02 | `contract_expiration_notice_period`, `work_permit_expiration_notice_period` |
| `hr` | PE-26 | `module_hr_skills` |
| `hr_attendance` | NS-04 | `attendance_barcode_source`, `attendance_kiosk_delay`, `attendance_kiosk_mode`, `attendance_kiosk_use_pin` |
| `hr_attendance` | System-generated · existing clock address | `attendance_kiosk_url` |
| `hr_attendance` | NS-05 | `attendance_device_tracking`, `attendance_from_systray` |
| `hr_attendance` | NS-06 | `absence_management`, `auto_check_out`, `auto_check_out_tolerance` |
| `hr_attendance` | NS-07 | `attendance_overtime_validation`, `hr_attendance_display_overtime`, `overtime_company_threshold`, `overtime_employee_threshold` |
| `hr_expense` | NS-10 | `company_expense_allowed_payment_method_line_ids`, `expense_journal_id` |
| `hr_expense` | NS-09 | `hr_expense_alias_domain_id`, `hr_expense_alias_prefix`, `hr_expense_use_mailgateway`, `module_hr_expense_extract`, `module_hr_expense_stripe`, `module_hr_payroll_expense` |
| `hr_recruitment` | NS-11 | `module_hr_recruitment_extract`, `module_hr_recruitment_survey`, `module_website_hr_recruitment` |
| `hr_timesheet` | NS-08 | `is_encode_uom_days`, `module_project_timesheet_holidays`, `project_time_mode_id`, `reminder_allow`, `reminder_user_allow`, `timesheet_encode_method` |
| `mail` | NS-14 | `alias_domain_id`, `email_primary_color`, `email_secondary_color`, `external_email_server_default`, `module_google_gmail`, `module_microsoft_outlook`, `restrict_template_rendering` |
| `mail` | NS-22 | `google_translate_api_key`, `sfu_server_key`, `sfu_server_url`, `tenor_api_key`, `twilio_account_sid`, `twilio_account_token`, `use_sfu_server`, `use_twilio_rtc_servers` |
| `microsoft_calendar` | CM-04 | `cal_microsoft_client_id`, `cal_microsoft_client_secret`, `cal_microsoft_sync_paused` |
| `microsoft_outlook` | WS-11 | `microsoft_outlook_client_identifier`, `microsoft_outlook_client_secret` |
| `om_hr_payroll` | NS-12 | `module_om_hr_payroll_account`, `payroll_from_spreadsheet` |
| `pb_ask_hr` | CM-03 | `pb_ask_hr_owner_id` |
| `pb_ess_workforce` | WF-24 | `pb_ess_portal_clock` |
| `pb_me_payai` | WS-17 | `pb_policy_ai_company_day`, `pb_policy_ai_on`, `pb_policy_ai_person_day` |
| `pb_me_project_time` | WF-24 | `pb_me_project_time_enabled` |
| `pb_payai_actions` | Read-only context · current company | `company_id` |
| `pb_payai_actions` | WS-16 | `payai_tier_decide`, `payai_tier_look`, `payai_tier_prepare`, `payai_voice_go_ahead` |
| `pb_payslip_review` | PY-12 | `pb_review_change_pct` |
| `pb_timesheet_approval` | AT-05 | `pb_timesheet_block_run`, `pb_timesheet_payroll` |
| `pb_zoho_sso` | WS-09 | `pb_zoho_sso_accounts_url`, `pb_zoho_sso_allowed_domains`, `pb_zoho_sso_auto_link_email`, `pb_zoho_sso_button_url`, `pb_zoho_sso_callback_url`, `pb_zoho_sso_client_id`, `pb_zoho_sso_client_secret`, `pb_zoho_sso_default_target`, `pb_zoho_sso_enabled`, `pb_zoho_sso_scope` |
| `portal` | NS-26 | `portal_allow_api_keys` |
| `product` | Outside payroll onboarding · weight and volume of stock | `product_volume_volume_in_cubic_feet`, `product_weight_in_lbs` |
| `project` | NS-08 | `group_project_stages`, `module_hr_timesheet` |
| `project_timesheet_holidays` | NS-25 | `internal_project_id`, `leave_timesheet_task_id` |
| `snailmail_account` | Outside payroll onboarding · physical sales invoices | `snailmail_color`, `snailmail_cover`, `snailmail_duplex` |
| `web_unsplash` | NS-24 | `unsplash_access_key`, `unsplash_app_id` |
| `website` | NS-28 | `cdn_activated`, `cdn_filters`, `cdn_url` |
| `website` | NS-13 | `auth_signup_uninvited` |
| `website` | NS-16 | `favicon`, `language_ids`, `shared_user_account`, `website_company_id`, `website_default_lang_id`, `website_domain`, `website_id`, `website_name` |
| `website` | NS-22 | `module_website_livechat` |
| `website` | Read-only context · enabled languages | `website_language_count` |
| `website` | NS-17 | `google_analytics_key`, `google_search_console`, `has_default_share_image`, `has_google_analytics`, `has_google_search_console`, `has_plausible_shared_key`, `plausible_shared_key`, `plausible_site`, `social_default_image`, `website_block_third_party_domains`, `website_cookies_bar` |
| `website_payment` | NS-29 | `active_provider_id`, `onboarding_payment_module` |
| `website_slides` | NS-18 | `module_mass_mailing_slides`, `module_website_sale_slides`, `module_website_slides_forum`, `module_website_slides_survey`, `website_slide_google_app_key` |

### Sources for updating this register

Use `pb_settings/static/src/js/settings_hub.js`, `settings_homes.js`, `workspace_settings.js`, `settings_studio.js`, `settings_inline.js`, `settings_inplace.js` and each module's `pb_settings_category` registration. Follow the owning model and studio for each configuration question. For original settings, check the authorised modules' inherited settings views on the server's own checkout. For approval processes, enumerate every XML record for `biz.approval.process`. Feature availability, country selection and the reader's permissions decide which subset belongs on any one plan.

For payroll use the Blueprint calendar, components, tax and finish services alongside Formula Studio, the payslip document studio and bank layout studio. For leave use both `leave_setup.py` and `leave_set_up.py`, plus policy editions. For overtime use both `pb_workforce_setup/models/rules.py` and `pb_attendance_policy/work_rules_engine.py`. For hiring and learning check their settings constants, country rules, templates and process-specific writers. Do not translate a database field or an AI interpretation directly into a configuration write.
