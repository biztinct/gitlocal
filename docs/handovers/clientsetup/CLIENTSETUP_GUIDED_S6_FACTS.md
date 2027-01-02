# Stage 6 facts: the 41 company and people questions (CO, PE, NS, OP-22)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s5`, HEAD `eb791e8a7`. Nothing was run, so runtime behaviour is read from code, not observed. Section 7 lists what is not verified. A line number with `~` is approximate.

**File short names** (paths relative to the worktree)

| Short | File |
|---|---|
| SA / PK / LPK / TPK / AP / RV / RD / RDR | `pb_client_setup/models/` `setting_adapters.py` / `packs.py` / `leave_packs.py` / `time_packs.py` / `approval_people.py` / `review.py` / `reading.py` / `reader.py` |
| QX / MQ | `pb_client_setup/data/` `questions.xml` / `more_questions.xml` |
| CPF / NAT / INP | `pb_settings/models/` `pb_company_profile.py` / `native_sections.py` / `inplace_settings.py` |
| ROOM / VIS / GRPS | `pb_group/models/` `pb_group_room.py` / `pb_group_visibility.py` / `pb_group_room_groupings.py` |
| ORG / OC / CC / LVL / HP | `pb_org_structure/models/` `org_board.py` / `org_common.py` / `cost_centre.py` / `job_level.py` / `hiring_pause.py` |
| JB | `pb_joining/models/board_review.py` |
| PROB / NOTE / RULE | `pb_probation/models/probation_policy.py` / `pb_offboarding/models/notice_policy.py` / `pb_contract_rules/models/contract_rule.py` |
| FST | `pb_form_studio/models/form_studio.py` |
| DOC / WKD | `pb_employee_vault/models/employee_document.py` / `weekday_location.py` |
| AST / BEN / EVT | `pb_assets/models/asset_category.py` / `pb_comp_ben/models/benefit.py` / `pb_zoho_bridge/models/event_rule.py` |
| RED | `pb_payroll_ai_insights/models/ai_redaction.py` |

**Words.** *Shared row* = a policy row with no company, used by every company in the database. *Service* = a public method the product's own screen calls, with its own rights check and validation. *Database-wide* = one value for every company on the site.

## 0. Common facts

### 0.1 What exists today

| Kind | Questions | What happens |
|---|---|---|
| Old adapter | CO-01, 02, 03, 04 (`Company`, SA:149), CO-05 (`Section`, SA:186), PE-04 (`CostCentres`, SA:686) | Calls the owning service. No read-back, undo, or ticks |
| To-do | CO-06, PE-01 (RV:448) | Kept for follow-up. PE-01 can also read department names from an attached workbook (`_departments`, RD:~141) |
| Link only | The other 33 | Review status `manual`, with a link from `_manual_link` (RV:99-138) |

No question in this stage has a pack yet.

### 0.2 The old adapters, end to end

| | `Company` (CO-01…04) | `Section` (CO-05) | `CostCentres` (PE-04) |
|---|---|---|---|
| Client types | One row of text cells; CO-04 is a file | One row of five text cells | Rows: name, code, company, team |
| Service | `pb.company.profile.save(values)` CPF:331 | `pb_save_section('branding', …, in_place=True)` NAT:120 | `pb.org.structure.save_cost_centre` ORG:~521 |
| Rights | `pb_settings.group_company_editor` or `base.group_system` (CPF:171) | `base.group_system` | HR manager or system (OC:54) |
| Refuses | More than one row; signed-in company differs from the chosen company; company name does not match (CO-02, 03) | Colour not `#rgb` or `#rrggbb`; no product name (NAT:98) | No name or code; repeated code; code already exists |
| Cannot do | A second company or address; clear a value (blank cells are skipped) | Use the attached logo file; one company only | Assign the team |
| Wrong behaviour | If every value is already right, the service raises "Nothing had changed", so a correct answer shows as a failure | Saves for **every company in the database** without saying so | The team cell is saved as a **note** only. `set_team_cost_centre` (ORG:~571) is never called |

### 0.3 How review shows the rest

- `_manual_link` sends **every** `PE-` question to `pb_org_structure.action_pb_org_jobs`. That is right only for PE-03, PE-04 and PE-24.
- CO-06…10, NS-02, NS-03, NS-19, NS-30 and OP-22 open the general Settings page.
- `_setting_names` (RV:81-97) names CO-01…05 only. `ongoing.py:37-42` shows current values for CO-01…03 only.

### 0.4 Limits that shape every pack

- A pack applies only with `base.group_system` and only while the plan is not live (PK:91-395).
- The pack flow cannot hold a "waiting for approval" result (S5 facts 0.4). CO-07 on an existing group hits this.
- `pb_client_setup` depends on `pb_settings`, `pb_guided_studio`, `pb_sidebar`, `biz_access`, `pb_doc_studio`, `pb_payroll_ai_insights` and `auth_signup` (`__manifest__.py:6`). It does **not** depend on `pb_group`, `pb_org_structure`, `pb_joining`, `pb_probation`, `pb_offboarding`, `pb_contract_rules`. Each pack must test `model in self.env` and be `blocked()` when it is missing.

## 1. The real settings and their owners

### 1.1 Company details (CO-01…04)

| Item | Fact |
|---|---|
| Fields | Exactly 13 (CPF:96-110): name, street, street2, city, zip, state_id, country_id, phone, email, website, vat, company_registry, logo |
| Services | `profile()` :204, `states(country_id)` :283, `save(values)` :331 |
| Which company | Always `env.user.company_id`, never `env.company` (:182-200). No company argument. A pack must refuse when the two differ |
| Checks | Name required. Email needs `@` and no space. State must belong to the country. Logo up to 6 MB of valid base64; **not checked to be a picture**. Text is **cut silently** at 256 (website 512) |
| Labels | The tax number label changes with the country (`vat_label`) |
| Fixed here | Currency, web address, the list of companies, the working-hours calendar (:91, :137) |
| Side effects | Audit line per change. Country is read by leave, holiday and policy code, so changing it is not cosmetic |
| Screen | "Settings › Your company", `pb_settings.action_pb_company_profile` |
| Several companies | `pb.settings.company_list_save(company_id, {name, country_id})` INP:282 edits name and country only. No service found that creates a company for a client |

### 1.2 Opening screen and brand (CO-05)

| Item | Fact |
|---|---|
| Fields | Section `branding` (NAT:9-26): brand name, product name, colour, website, loader logo or its address |
| Scope | System parameters: **database-wide** |
| Service | `pb_read_section` NAT:62, `pb_save_section` NAT:120 |
| Logo | An upload replaces one **public** attachment in place (`biz_debrand/models/res_config_settings.py:195-214`). The bytes are never read back, and the old picture is overwritten, so **an uploaded logo cannot be undone**. An address can |
| Separate setting | Employee phone app name and icon: `save_phone_app` INP:90 |

### 1.3 Group, rates, scopes, groupings (CO-07…10)

| Topic | Service | Facts |
|---|---|---|
| Group | `pb.group.room.save_group(vals)` ROOM:768 | Currency required; rate rule is month end, payment date or month average; year starts in month 1-12; split pay is "Each entity pays its own days" or "Home pays, the other entity is charged". Omitted `note` and `code` are **cleared** |
| Changing an existing group | same | A change to currency, rate rule, year start or split pay goes to `pb.fx.proposal`. If not applied at once it returns `room['proposal']` and writes nothing, including name and members |
| Members | `set_members` ROOM:830 | Moves a company out of another group and **switches an archived company back on** |
| Remove a group | None found | Undo of a created group is not possible through a service |
| Rights | `_can_write` ROOM:93 | Administrator or `pb_group.group_group_admin` |
| Exchange rates | None | `pb_group.action_pb_exchange_rates` ("Exchange rates") and an in-place list both use plain create and write. `fx_approval.py:231-285` holds a **write** for approval when a route exists; a **create is not held** |
| Who sees what | `set_visibility(user_id, kind, ref_id, note)` ROOM:619, stored by `set_for` VIS:402 | One row per person: "Everything", "One country", "One company", "One division". It only narrows. Blank kind removes the row. No site scope. `preview_visibility` ROOM:626 writes nothing. No email call seen |
| Groupings | GRPS `start_grouping` :192, `rename_unit` :279, `publish_grouping` :373, `archive_grouping` :403 | Database-wide, behind the switch `pb_group.groupings`. Publishing needs staff who already have values in the chosen field |
| Screens | "Group" `pb_group.action_pb_group`; "Grouping" `pb_group.action_pb_grouping_studio` | |

### 1.4 Jobs, levels, cost centres, pauses, departments

All on `pb.org.structure`; screen `pb_org_structure.action_pb_org_jobs` (window title "Jobs", card "Job structure"). It works over all ticked companies, so pin `allowed_company_ids`.

| Topic | Service | Facts |
|---|---|---|
| Job | `add_job({name, level_id})` ORG:298; `save_job` :253; `set_job_active` :317 | Name up to 128; a repeat is refused, archived jobs included. Archive is refused when people hold the job or a hiring request is open. No job family on a job |
| Level | `save_level` :387; `move_level` :411; `archive_level` :428; `job_levels` :367 | **Leaving out `company_id` makes the level shared with every company**, also on edit. Leaving out `description` clears it. Archive refused while jobs use it |
| Cost centre | `get_cost_centres` :463; `save_cost_centre` :521; `set_cost_centre_active` :544 | Code unique per company. Creating one relinks existing contracts whose text matches the code (CC:113-116). Name defaults to the code. Omitted note is cleared |
| Team's cost centre | `set_team_cost_centre(department_id, cost_centre_id)` :571 | Writes no existing contract; used for new contracts only. Must be the same company |
| Hiring pause | `get_pauses` :702; `set_pause(kind, res_id, paused, reason)` :735 | Company, team or role. Reason required, cut at 240. Starts now: **no start date**. Posts a note on the record. HP:40-121 refuses new requests, sending in, opening and publishing roles while paused |
| Pause rights | OC:58 | Hiring manager, HR manager or system |
| Department | **None** | No product service creates one. Only importers do, e.g. `employee_import_wizard.py:695-707`, which matches by name with no company filter |

### 1.5 Probation, notice, fixed-term rules

| | Probation | Notice | Fixed-term |
|---|---|---|---|
| Model | `pb.probation.policy` PROB:25-63 | `pb.notice.policy` NOTE | `pb.contract.rule` RULE:31-75 |
| Values | Months 2; review lead 21 days; feedback window 3 days; extra days 1; extension 1 month; colleagues 3 to 4 (1-10); two reviewers | Days 30 | Contracts in a row; months each; total months (0 = no limit); gap 30 days |
| Seeds, shared | VN 2 months, IN / SG / ID 3, elsewhere 2 | VN 45 days, elsewhere 30 | VN 2 in a row and 36 months each; ID 60 months total |
| Which row wins | First by sequence, then id, among shared **and** own rows | Same (NOTE:78-85) | Own company first, then shared (RULE:96-111) |
| Effect | Review dates and steps | Suggests the last working day; HR can change it | Warns and asks for a reason; never blocks |
| Bounds | None on days or months; 0 falls back | No service-level bounds seen | 0 or more |
| Save service | **None**, native list | **None**, native list | **None**, native list |
| Screen | "Probation policies" `pb_probation.action_pb_probation_policy` | "Notice policies" `pb_offboarding.action_pb_notice_policy` | "Fixed-term contract rules" `pb_contract_rules.action_pb_contract_rule` |
| Write rights | Lifecycle admin or system | Same | HR manager, lifecycle manager |

**Two traps, read from code.** (1) The notice docstring says "a company's own beats a shared one", but the search does not do that. An own row at the default sequence 10 can lose to the shared Vietnam row (also 10, lower id). Probation searches the same way (PROB `policy_for_country`). (2) The person's "country" is work address, then **nationality** (`country_id`), then company country. A foreign national with no work address country gets the wrong country's rule.

### 1.6 Expiry warnings (NS-02): four settings, no service

| Setting | Default | Scope | Used for |
|---|---|---|---|
| `res.company.contract_expiration_notice_period` (`hr/models/res_company.py:16`) | 7 | Company | HR to-do, on the exact day only |
| `res.company.work_permit_expiration_notice_period` (:17) | 60 | Company | Same |
| `pb_contract_lifecycle.lead_days` (`contract_common.py:100`) | 60 | Database | Contract decision reviews. A separate automatic switch, off by default, can email managers |
| `pb_employee_vault.expiry_warn_days` (DOC:32) | 30 | Database | One HR to-do per expiring document |

The repo's `hr` is an older copy of the server's module. Check the server's version before building.

### 1.7 Working-hours calendar (NS-03)

- Field: `res.company.resource_calendar_id`. The company profile refuses it (CPF:137). No service of ours changes it.
- It is read by the pay calendar, clocks, holidays, joining, lifecycle, probation, remote work, attendance rules, shift grids and new hires. Holiday saves stop without it: "Choose the company's normal working calendar first" (`pb_workforce_setup/models/holidays.py:258`).
- Doors: the Workforce setup holidays step opens the calendar list (`step_holidays.js:443`). The old "Normal working calendars" card is removed by `takeover.js:70`. That list edits calendars; it does **not** choose which one the company uses. **No product screen was found that does.**

### 1.8 Joining day (PE-15)

`pb.joining.board.settings(vals)` JB:~378 writes `pb_joining_day_place` and `pb_joining_day_bring` on `env.company`, each cut at 500, HR rights. It also accepts `auto_invite`, a **database-wide switch that sends joining links**. A pack must never pass that key. Start time and contact are set per joiner, not per company. `settings` itself sends nothing.

### 1.9 Simple lists with no save service

| Topic | Model, screen | Fields | Missing against the question | Write rights |
|---|---|---|---|---|
| Document types PE-10 | `pb.employee.document.category` DOC:36; "Document Categories" | Name, code, requires expiry, order. Database-wide | Who provides it; a reminder per type | HR or payroll manager |
| Equipment PE-16 | `pb.asset.category` AST; "Asset categories" `pb_assets.action_pb_asset_category` | Name, code (2-4 letters, unique in the database), kind, "Every joiner gets one", company | Team, timing. Physical things are always expected back | Assets manager |
| Benefits PE-22 | `pb.benefit.plan` BEN:48; "Benefit plans" `pb_comp_ben.action_pb_benefit_plan` | Name, kind, provider, website, country, cover text, who is covered automatically, company | Rules by team or job | Pay team |

For benefits, "Everyone, from the day they join" adds future joiners by itself (BEN:144). "Cover everyone who qualifies now" is a separate button (BEN:227) a pack must not press.

### 1.10 Fields and the staff's own page (PE-07, 08, 09)

| Item | Fact |
|---|---|
| New field | `create_field(host_key, vals)` FST:1061. Adds a real database column, refuses while the system is busy with pay, type can never change. Form builder administrators only |
| Lists and pay | `list_ok`, `formula_ok` through `update_field` FST:1147, for **custom fields only** |
| Staff page | `update_portal(model, name, vals)` FST:1974: `portal_show`, `portal_edit`, `portal_mode` (`approve` or `instant`). Refuses forbidden fields; sensitive ones always need HR approval (`_pbfs_set_portal` FST:~337) |
| Linked ticks | Turning "shown" off also turns "can change" off. Turning "can change" on turns "shown" on |
| Scope | Field settings and layouts have no company: database-wide |
| Screens | "Form builder", "My Payobook page" |
| Fixed requests | Family, ID paper, photo and marital status changes have their own approval (`pb_me_details/models/detail_request.py:30`) |

### 1.11 Other owners

| Topic | Where | Service? |
|---|---|---|
| Weekday workplaces PE-02 | `pb_weekday_location_defaults` and a fallback location on the company form (WKD) | No. One location copied to all empty weekdays of **new** staff. No pattern per team or day |
| HR partner rules PE-05 | `pb.hrbp.rule`, "HR partner rules" | No save service seen; `backfill` changes existing people |
| Letters PE-11, 12 | Documents, `pb_doc_studio.action_pb_doc_studio`; `create_blank` :1311, `save` :1044 | Yes, but it is a document editor |
| Checklists PE-13 | `pb.journey.template`, "Journey checklists" | No. Plain writes; steps may send email |
| Outside changes PE-23 | `pb.zoho.event.rule` EVT, "Arrival rules" | No. First match wins; can start joining or leaving checklists |
| Work in another company PE-25 | `pb.assignments` in `pb_workseg`, "Where they work" | Per person and dates; company default is the group's split-pay choice |
| Skills PE-26 | `hr_skills`, and the Training screens | No simple setting |
| New contract flags OP-22 | `is_contract_component` and `requires_new_contract` on each pay item (`formula_rule.py:694, :778`) | Belongs to the pay scheme |
| Screen language CO-06 | Per person: at sign-in (`pb_login_language`), or `set_preferences` (`account_desk.py:229`) | No company rule |
| Sign-ins | `send_invitation` (`account_desk.py:207`); adding a user (`pb_access_facade.py:~1387`) | **Both send email.** Not asked in this stage; no pack here may call them |
| Privacy notice | `pb.privacy.notice.action_publish` (`pb_me_privacy/models/notice.py:109`) | Publishing asks everybody again. No stage 6 question covers it |
| Employee number | No numbering setting found | Comes from the staff file |

## 2. The questions

Verdicts: **A** real setting with a save service; **B** real setting, but no safe service or it belongs to another flow; **C** same setting as another question; **D** implementer; **E** file or list of people. Shape is `list` unless shown.

| Key | Line | Question, short | Verdict | Setting and what to do |
|---|---|---|---|---|
| CO-01 | QX:323 | Legal name, tax and registration number | **A** | Company profile. One company only |
| CO-02 | QX:336 | Registered address | **A** | Company profile. Country and state as choices |
| CO-03 | QX:353 | Phone, email, website | **A** | Company profile |
| CO-04 | QX:367 | Logo (file) | **A** | Company profile. One logo; payslip logo is PY-14 |
| CO-05 | QX:378 | Name, colour, logo as the app opens | **A** | `branding`, database-wide. Leave the uploaded logo out |
| CO-06 | QX:393 | Languages | **D** | Per person, and per letter in Documents |
| CO-07 | QX:405 | Group companies and totals | **B** | Create only, when no group exists. Otherwise Group screen |
| CO-08 | QX:420 | Exchange rates | **D** | Finance, "Exchange rates" screen |
| CO-09 | QX:435 | Who may see which figures | **A** | `set_visibility`. Overlaps WS-19 companies |
| CO-10 | QX:447 | Employee group names | **B** | Grouping studio, after staff are in |
| NS-03 | QX:1317 | Usual working-hours calendar | **B** | Needs a new guarded service. Holidays part is WF-05 |
| NS-19 | QX:1435 | Accounting currencies and accounts | **D** | Overlaps PY-23 |
| NS-30 | QX:1510 | Entries between companies (choice) | **C** | NS-19 and PY-23 |
| PE-01 | MQ:3 | Departments | **D** | No create service. Keep the to-do; staff file import can create them |
| PE-02 | MQ:15 | Workplace each weekday | **B** | On/off and one fallback place only |
| PE-03 | MQ:29 | Jobs and levels | **A** | `save_level`, `add_job`. Family cell has no home |
| PE-04 | MQ:43 | Cost centre per team | **A** | `save_cost_centre` plus `set_team_cost_centre` |
| PE-05 | MQ:57 | Who reports to whom, HR contact | **E** | Staff file or Org chart. HR partner rules by hand |
| PE-06 | MQ:72 | Employee list (file) | **E** | Import |
| PE-07 | MQ:82 | Extra details to keep | **D** | Form builder |
| PE-08 | MQ:97 | Details staff see or change | **B** | `update_portal` on a short fixed list. Approver is AP-34; bank is AP-45 |
| PE-09 | MQ:112 | Details in lists or pay | **C** | Same field settings as PE-07 |
| PE-10 | MQ:126 | Documents and expiry | **B** | Simple list, needs a service. Reminder is NS-02's fact |
| PE-11 | MQ:140 | Letters (file) | **E** | Documents |
| PE-12 | MQ:150 | Letter look and signer | **C** | PE-11, inside each document |
| PE-13 | MQ:166 | Joining, moving, leaving checklists | **D** | Journey checklists |
| PE-14 | MQ:181 | Checklists under way (file) | **E** | By hand at go-live |
| PE-15 | MQ:191 | What to bring and where to go (words) | **A** | Two joining texts |
| PE-16 | MQ:201 | Equipment for joiners | **B** | Simple list, needs a service |
| PE-17 | MQ:216 | Contract types and benefits | **D** | Benefits part is PE-22; amounts are PY-07 |
| PE-18 | MQ:230 | Fixed-term limits (rules) | **B** | Policy row, needs a service |
| PE-19 | MQ:245 | Probation length and review (rules) | **B** | Policy row, needs a service |
| PE-20 | MQ:261 | Probation extended (rules) | **C** | Same row as PE-19 |
| PE-21 | MQ:273 | Notice when leaving (rules) | **B** | Policy row, needs a service |
| PE-22 | MQ:285 | Benefit plans | **B** | Simple list, needs a service |
| PE-23 | MQ:301 | Changes from another system (rules) | **D** | Arrival rules |
| PE-24 | MQ:315 | Hiring paused | **A** | `set_pause`. No date, no "who can lift it" |
| PE-25 | MQ:328 | Work in another company (rules) | **D** | Default is CO-07's split pay |
| PE-26 | MQ:344 | Skills | **D** | Skills screens |
| NS-02 | MQ:1807 | Expiry warnings (rules) | **B** | Two company numbers, needs a service |
| OP-22 | MQ:2226 | Changes needing a new contract (rules) | **D** | Pay item flags in the scheme |

**Count:** A 10, B 12, C 4, D 11, E 4 = 41.

## 3. Patterns

| Pattern | Questions | Reuse | New service? |
|---|---|---|---|
| **P1 Company values** | CO-01, 02, 03, 04, PE-15 | `CompanyValues` TPK:524 | No |
| **P2 Site brand** | CO-05 | `SettingsSwitches` TPK:~757 | No |
| **P3 Named rows** | PE-03, PE-04, PE-24 | `Shifts` PK:635 for rows, `TimeChecks` PK:~920 for ticks | No |
| **P4 Person scope** | CO-09 | `ApprovalPeople` AP:15, `approval_name` matching | No |
| **P5 Country policy** | PE-19 with PE-20, PE-21, PE-18, NS-02 | `CompanyValues` | **Yes**, in each owning module |
| **P6 First group** | CO-07 | `CompanyValues` | No, but creation cannot be undone |

### 3.1 Behaviour per pattern

| | P1 | P2 | P3 | P4 | P5 |
|---|---|---|---|---|---|
| Snapshot | `profile()` or the two texts | The section, without logo bytes | Rows, ids, active state, team links, pause reasons | The person's row, or none | Own row values, or none |
| Undo | Save the old values. An empty old logo needs an explicit clear | Save the old values | Archive what was created; restore changed links and reasons | Restore the row, or blank kind to remove it | Restore, or archive the created row |
| Refuse | `user.company_id` differs from the company; second row; text longer than the limit, instead of a silent cut | Not `#hex`; uploaded logo | Shared level; archived job or cost centre with the same name; team of another company | Unknown or ambiguous person; a site; a company they do not hold | Shared row: never edit it; other country than the company's |
| Treat as success | "Nothing had changed" when the read-back matches | Same | Row already exists and matches | Same scope already set | Same values |
| Asked later | Never | Never | PE-04 team and PE-24 team: no departments yet. PE-24 job: no jobs yet | Only one company and no divisions | NS-02: none |
| Fixed cells | Currency, web address | None | Job family | "Everything" does not widen access | Reviewers, unless matched as people |

### 3.2 Ticks (server-checked, never sent by bulk save)

| Pack | Tick text, draft |
|---|---|
| CO-01, 02, 04 | "This appears on documents for everyone in this company." |
| CO-02, country changed | "Changing the country can change leave, holidays and other rules." |
| CO-05 | "This changes the opening screen for every company on this site." |
| PE-03, 04 | None needed, except a code already written on contracts: "{n} contracts will be linked to this cost centre." |
| PE-15 | "New joiners will read this." |
| PE-24 | "Hiring stops now. Open roles are taken off the careers page." Confirm the second sentence on a clone |
| CO-09 | "{name} will see fewer figures." |
| PE-18, 19, 21 | "This applies to staff in {country} from now on." |
| CO-07 | "This cannot be undone here", plus "{company} moves from {group}" when true |

**Email.** None of the services proposed for P1-P6 was seen sending email. Those that do are `send_invitation`, adding a user, joining invitations, `auto_invite`, journey steps and the automatic contract review. No stage 6 pack may call them. `set_pause` posts a record note; whether followers are notified by it is not verified.

### 3.3 What the new P5 services must do

One method pair per owning module, for example `company_policy()` and `company_policy_save(values)`:

1. Check the module's own write right, then act on `env.company` only.
2. Create or update **that company's row**. Never write a shared row.
3. Make the own row win. Either fix the search to try the company first, as RULE:96-111 does, or place its sequence below the shared rows. Fixing the search is better, but it can change results for live clients who already have own rows, so check for those first.
4. Add bounds: months 1-24, notice 0-365 days, and so on (owner to agree).
5. Return the effective values, so the pack can read back what staff will actually get.

## 4. Traps

### 4.1 Wording that promises too much

| Key | Promise | Reality |
|---|---|---|
| CO-01 | "List each legal company separately" | One row, one company |
| CO-02 | A workshop with its own address | One registered address |
| CO-03 | Different contact per document | One set |
| CO-04 | Wide logo on letters, square on payslips | One company logo |
| CO-05 | "in blue", a logo file | Needs a colour code; the file is ignored |
| CO-08 | "Finance approves the April rate separately" | A new rate is not held for approval |
| CO-09 | A site manager sees their own site | No site scope |
| NS-03 | Staff groups on other calendars, holidays | Company default only; WF-05 for holidays |
| PE-02 | Monday to Thursday here, Friday at home | One place for all empty weekdays, new staff only |
| PE-04 | A cost centre for each team | Today only a note |
| PE-10 | A reminder one month before, per type | One number for the whole site |
| PE-16 | Boots for the warehouse, laptops for the office | Every joiner or nobody |
| PE-18 | HR reviews each renewal | A warning only |
| PE-20 | "HR has five days" | Extra days can be used once per review |
| PE-21 | Notice by staff group or signed contract | By country only |
| PE-24 | Starts later; the site manager lifts it | Starts now; lifting follows access rights |

### 4.2 Highest risk

1. **Policies that do not take effect** (1.5). The save would read back correctly from its own row while staff still get the shared row. Verify with the effective value, not the row.
2. **Changes that reach other companies:** CO-05, PE-08, PE-10, CO-10, a level saved without a company, any edit to a shared policy row.
3. **PE-24 stops live hiring at once.**
4. **NS-03 touches pay, leave and attendance together.** It is also what other packs wait for.
5. **`auto_invite` sits in the same service as PE-15.** Send the two text keys only.

### 4.3 Wrong review links

| Keys | Should open |
|---|---|
| CO-07, CO-09 | `pb_group.action_pb_group` |
| CO-08 | `pb_group.action_pb_exchange_rates` |
| CO-10 | `pb_group.action_pb_grouping_studio` |
| PE-05 | `pb_orgchart.action_pb_orgchart` |
| PE-06 | The staff import; confirm the right door (7) |
| PE-07, 09 | `pb_form_studio.action_pb_form_library` |
| PE-08 | `pb_form_studio_portal.action_page_builder` |
| PE-10 | `pb_employee_vault.action_document_category` |
| PE-11, 12 | `pb_doc_studio.action_pb_doc_studio` |
| PE-13, 14 | `pb_lifecycle.action_journey_template` |
| PE-16 / PE-22 | `pb_assets.action_pb_asset_category` / `pb_comp_ben.action_pb_benefit_plan` |
| PE-18 / 19, 20 / 21 | The three policy lists in 1.5 |
| PE-23 / PE-25 | `pb_zoho_bridge.action_zoho_event_rule` / `pb_workseg.action_pb_assignments` |
| NS-03 | Workforce setup, holidays step |

Several of these are plain lists rather than premium screens.

### 4.4 The same fact in two places

- Expiry warnings: four settings (1.6). PE-10, PE-18 and NS-02 all ask about them.
- Company access: WS-19 grants companies; CO-09 narrows within them.
- Approvers in PE-08, 18, 19, 20 and 24 belong to AR-01, AR-03, AP-32, AP-34 and AP-45. Do not save them here.
- Split pay: CO-07 and PE-25. Allowance amounts: PE-17 and PY-07. Logo: CO-04, CO-05, PY-14.

### 4.5 Personal data

- Before an AI call, known names, capitalised names of two or more words, emails, Vietnamese-style phone numbers and digit runs of nine or more are masked (RDR `prepare` ~:140, RED:186-195).
- **Not masked:** a single unknown first name, phone numbers in many other formats, most street addresses, and ID or tax numbers with letters or punctuation.
- Only names are put back. A company phone, email or nine-digit tax number becomes `[phone]`, `[email]` or `[number]`, so **the reader cannot fill CO-01 or CO-03 correctly**. Keep those cells typed by the client and refuse any value containing a placeholder.
- `_targets` (RD:~224) skips WS-19, CO-04, AR-03, AR-04, files and words. Add **CO-09**: a name in a document must never set someone's access. `ApprovalPeople.read_parts` already returns nothing.
- "Read everything" can include attached topic files; only the two approval questions are excluded (RD:~126). A staff list attached to PE-06 is therefore in scope. Exclude PE-05, 06 and 14.

### 4.6 Brand and customer names

A pattern search of the owning modules found no user-visible "Odoo" string. No customer name was found in either question file. `zoho` appears only in technical ids. The search was by pattern, not a reading of every string.

### 4.7 Small

- Re-adding a job, level or cost centre after undo meets the archived one. Bring it back instead of creating again. Levels have no restore service.
- `move_level` renumbers all visible levels, shared ones included. Set the order by creating in sequence.
- `save_group` and `save_cost_centre` clear omitted notes. Send existing values back.
- `archive_level` counts jobs in use, so undo levels only after undoing their jobs.

## 5. Tests to copy

| For | File |
|---|---|
| Company profile rights, wrong company, bad logo | `pb_settings/tests/test_company_profile.py:153-275, :344, :363` |
| Branding round trip | `pb_settings/tests/test_settings_inplace.py:135` |
| Section rights and allowed fields | `pb_settings/tests/test_native_sections.py:8, :13` |
| Levels, jobs, archive rules | `pb_org_structure/tests/test_org_structure.py:132`, `test_settings_jobs.py:32, :66, :77` |
| Other company stays apart; pauses and rights | `test_org_structure.py:279, :297, :331` |
| Scopes, narrowing, preview | `pb_group/tests/test_p7_visibility.py:103-187, :249` |
| One group per company | `pb_group/tests/test_group.py:195` |
| Company rule wins | `pb_contract_rules/tests/test_contract_rules.py:187`. Write the same for probation and notice: it should fail today |
| Joining settings | `pb_joining/tests/test_board.py:39` |
| Pack flow, undo, ticks, people | `pb_client_setup/tests/` `test_packs.py`, `test_time_packs.py`, `test_leave_packs.py`, `test_approval_people.py`, `test_review.py` |

New tests every pack needs: second company untouched; module missing; no change counts as success; undo restores exactly; tick missing is refused; no `mail.mail` row created.

## 6. Recommended split, in risk order

| Task | Content | Risk |
|---|---|---|
| **T1** | Correct the review links (4.3), the wording (4.1), and the AI reading exclusions (4.5). No saves | Low |
| **T2** | P1: CO-01…04 and PE-15. Retire the `Company` adapter | Low |
| **T3** | P3 without pauses: PE-03, PE-04 with a real team link. Retire `CostCentres` | Medium |
| **T4** | P2: CO-05 with its tick, no uploaded logo. Retire `Section` | Medium |
| **T5** | P4: CO-09 | Medium: access |
| **T6** | PE-24 pause, with its tick | Medium: live effect |
| **T7** | P5: services and search fix in the owning modules, then PE-19 with PE-20, PE-21, PE-18, NS-02 | High: changes existing rules, needs a server clone check |

T2 can start at once. T7 should be its own release.

### 6.1 Leave out, and why

| Keys | Why |
|---|---|
| NS-03 | Very wide effect and no choosing screen. Build a proper screen first, then a pack |
| CO-07 | Creation cannot be undone and later edits need approval. Few clients need it |
| CO-10 | Needs staff first |
| PE-08 | Site-wide, and overlaps Form builder and approvals |
| PE-10, 16, 22 | Need three new services, and the questions ask for more than the settings hold |
| PE-02 | The setting cannot express the question |
| C, D and E rows | No separate simple setting; a correct link is the useful improvement |

### 6.2 Owner decisions

| # | Choice | Recommendation |
|---|---|---|
| 1 | A company sets its own notice or probation length, but the shared default can still win. Fix it so the company's own rule always wins? Clients who already have their own rule may see dates change | Yes, after listing which clients that affects |
| 2 | The opening screen's name and colour are shared by all companies on a site. Let the client change them with a clear warning, or keep this with us? | Allow it with the warning |
| 3 | Pausing hiring takes effect immediately. Allow it from client set-up? | Yes, with a tick |
| 4 | There is no clear screen to choose a company's usual working week. Build one before asking the client? | Yes, as separate work; until then we set it |
| 5 | Hide the two accounting questions (NS-19, NS-30) while payroll does not post to accounts? | Hide them |
| 6 | Departments cannot be added from any everyday screen. Add an "Add a department" button in Job structure? | Yes. It would move PE-01 to a real saved answer |
| 7 | Contract, permit and document warnings use separate numbers. Ask once and fill the matching ones, or keep them separate? | Ask for two numbers, contract and permit; leave the site-wide ones alone |

## 7. Not verified

- Nothing was run: no server, test or browser check. Read-back, undo and tick behaviour are proposals.
- The server's own `hr` fields and defaults (1.6), since the repo copy is older.
- Which live clients already have their own probation or notice rows.
- Whether the note posted by `set_pause` emails followers, and how already published roles look on the careers page while paused.
- Everything a company country change affects.
- The full staff import path, including whether the current Import screen creates departments, and which door PE-06 should open.
- The complete list of fields the staff page forbids or treats as sensitive.
- Whether another module adds a save service for HR partner rules or document types.
- Line numbers marked `~`, and those in 1.3 to 1.8 taken from earlier reading in this study, should be rechecked before editing.
