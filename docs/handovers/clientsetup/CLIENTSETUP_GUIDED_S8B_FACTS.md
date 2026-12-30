# Stage 8b facts: connected systems and reports (20) and your workspace (45)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s5`. Code read at `ab7392965`; HEAD is now `b499d4520`, which only adds stage 6 documents. Nothing was run. Behaviour is read from code, not observed. Section 7 lists what is not verified.

**File short names**

| Short | File | Short | File |
|---|---|---|---|
| SA / PK / LPK / TPK / APP / RV / QE / RD / RDR | `pb_client_setup/models/` `setting_adapters.py` / `packs.py` / `leave_packs.py` / `time_packs.py` / `approval_people.py` / `review.py` / `question_editor.py` / `reading.py` / `reader.py` | QX / MQ | `pb_client_setup/data/` `questions.xml` / `more_questions.xml` |
| NAT / INP | `pb_settings/models/` `native_sections.py` / `inplace_settings.py` | CRON / MAPA | `pb_hr_payroll_formula/models/` `integration_cron.py` / `mapping_approval.py` |
| COCK | `pb_import_advanced/models/connector_cockpit.py` | POLD | `pb_me_payai/models/policy_desk.py` |
| LANE / RAPP | `pb_updates/models/updates_lanes.py` / `pb_records/models/records_approval.py` | VEND | `pb_vendor_access/models/pb_vendors_facade.py` |
| FVIEW | `pb_filter_kit/models/filter_view.py` | ROOM / ASSM | `pb_decision_room/models/` `pb_decision_room.py` / `pb_decision_assumptions.py` |
| SUP | `pb_tenancy/models/support.py` | TEN | `pb_tenants/models/service.py` |
| TWO | `biz_access/models/two_step_rule.py` | RED | `pb_payroll_ai_insights/models/ai_redaction.py` |

**Who is who.** *Platform administrator* = `base.group_system`. On a client's own database that is Payobook, not the client (`pb_vendor_access/hooks.py:610-722`). *Tenant administrator* = the client's top role (abilities `hooks.py:655-691`). It has no `base.group_system`. *Platform team* = Payobook staff on the apex site, "Tenants" screen (`pb_tenants`).

## 0. Common facts
### 0.1 What exists today
| | WS-16 | WS-19 | The other 63 |
|---|---|---|---|
| Adapter | `Section` SA:186 | `Access` SA:220 | **None.** Keys such as `ws_07`, `cm_01`, `in_01` name no pack, so `adapter_for` (SA:849) returns nothing. WS-01 to WS-06 and IN-16 have no key at all |
| Client sees | Two choices: "Look things up", "Prepare a change for a person to check" (QE:10) | Free-text cells | Free-text cells from `answer_hint`; plain Yes / No for a choice (WS-08 has its own two, QE:9); a file box; the path editor (CM-07) |
| Payload | `{choice, words}` | `{rows}` | `{rows}`, `{choice, words}`, `{words}`. A file answer has no payload (`_legacy_answer` returns `{}`) |
| Apply | `pb_save_section('payai_can_act', …, in_place=True)` SA:212-216 | `pb.access.grant(role, user, reason)` SA:242 | Nothing. Status `manual`, with a link |
| Who | Platform administrator (NAT:57) | Access team (`_require_manage`) | |
### 0.2 What is wrong with the two old adapters
| Key | Problem |
|---|---|
| WS-16 | Always switches "look" **on** (off by default on a client database). Silently switches "decide" **off**. No "nothing" choice. Ignores the voice switch. No read-back, no undo, no tick |
| WS-19 | **Gives real access from a client's answer.** Matches by exact user name and exact role name (SA:236-240). No undo. The hint asks for dates and cover, but any date or cover is refused (SA:229-233). `grant` writes permission groups at once, or raises an approval request when a route exists (AP-50) |
### 0.3 Rules that shape this stage
- `_review_plan` (RV:41-57): only a platform administrator confirms; an analyst reads. So today **Payobook presses Confirm, not the client**.
- `pb_save_section` and `pb_read_section` also need a platform administrator (NAT:57). A client's Tenant administrator cannot repeat WS-16 or CM-03 on the Settings page. This breaks the self-service rule (Q2).
- `CompanyValues` (TPK:524), `SettingsSwitches` (TPK:757) and `ConditionalValues` (TPK:330) support yes/no, number and time cells only. **There is no person cell**; stage 3 has the matcher (`approval_person` SA:51, `approval_staff` SA:31).
- The pack flow cannot hold "waiting for approval" (S5 facts 0.4). This decides IN-02.
### 0.4 Other readers of these answers
| Reader | What |
|---|---|
| `document.py:70, :128`, `reading.py:130`, `controllers/answers.py:240` | IN-16 is the "own words" question. Keep its key and shape |
| RD:226 | WS-19 is never a target for AI reading |
| `checks.py`, `cases.py`, `past.py` | Read none of these keys. OP-24 only describes what the Checks page already does |
| `ongoing.py:60-` | No current value is shown for any of these 65 |

## 1. The real settings
### 1.1 Workspace, domain, plan, bills, go-live (WS-01 to WS-06)
All on the platform database only: `pb.tenant` and `pb.tenants`. Every method starts with `_require_admin` (TEN:273).

| Fact | Service | Side effect |
|---|---|---|
| Web name | `check_slug` TEN:723 (3-30 letters, digits, hyphens; reserved names), then `provision_start` TEN:740 | Creates a database, address and certificate |
| Own domain | `domain_add` TEN:2952, `domain_check` :2964, `domain_activate` :2982 (runs a server script), `domain_remove` :3004 | DNS and certificate |
| Administrator name and email | Fields of the provisioning form (TEN:740-) | A later invitation is an email |
| Plan, parts, trial | `billing_service.py:775 tenant_set_plan`, `feature_service.py:220 features_set` | Bills and features change at once |
| Billing email | `billing_service.py:1345 tenant_billing_save` | |
| Go-live date | No setting | |

On the client database the values are read-only copies (`pb_tenancy/models/standing.py`). The set-up runs on the client database, so **no pack can reach these**. Screen title is "Tenants" (`pb_tenants.action_pb_tenants`); the review link calls it "Tenant Mission Control" (RV:103), and that action does not exist on a client database.
### 1.2 Sign-in, passwords, support visits, email, AI providers (security)
| Area | Setting | Service and rights | Rule for this stage |
|---|---|---|---|
| Zoho sign-in | 7 database-wide values in section `zoho_sso` (NAT:9-27); the client secret is write-only (NAT:40) | `pb_save_section`, platform administrator | No pack. Empty domains = each identity approved by hand; matching by email only for listed domains |
| Two-step sign-in | `biz_access.two_step_required` | `set_two_step_setting` TWO:224, access team. **Saving signs out people without a code app** | No pack |
| Idle sign-out | `biz_access.idle_minutes` 0/15/30/60/120 | `set_idle_setting` (`idle_rule.py`) | No question asks it |
| Password rules | Minimum 8 is a constant (`account_password.py`). No policy setting | | Do not promise one |
| Reset by email, invitation only | Original application settings | Platform administrator | No pack |
| Support visits | `pb_tenancy.support_allowed`, missing = allowed | `support_set_allowed` SUP:339; platform administrator or access manager. **Off ends every live visit**, perhaps the confirming person's own | No pack. The client owns this switch |
| Each visit's approval | Process `support` = AP-56 | Stage 3 | |
| Outgoing email | One server per company, encrypted, starts off | `email_sender_save` INP:137; platform or Tenant administrator (INP:109). Needs a password | No pack |
| Sender **name** | **No field.** Only the address and a server name | | WS-10 promises one |
| Password reset message | `res.company.pb_reset_password_template_id` | Only through the email server form, which needs a complete server | No pack |
| AI connection | `payroll.ai.config` | `settings_save_provider`, AI administrator; starts off; the key is never shown again | No pack |
### 1.3 What PayAI may do (WS-16)
Four switches per company (`pb_payai_actions/models/res_company.py`): `payai_tier_look`, `payai_tier_prepare`, `payai_tier_decide`, `payai_voice_go_ahead`.

| | Fact |
|---|---|
| Defaults | On only on the master database, so **off** for a client. Voice is always off (:42) |
| Service | `pb_save_section('payai_can_act', {...}, in_place=True)` NAT:120. Company fields. Sends only the keys given, so one switch can be saved without touching the others |
| Screen | Settings, step "What may PayAI do for people?", `pb_lens: 'payai_can_act'` |
| Effect | At once, for everyone in the company |
### 1.4 Staff questions about policies (WS-17)
Company fields: `pb_policy_ai_on` (off), per person a day (10), per company a day (200).

| | Fact |
|---|---|
| Service | `pb.policy.desk.set_switch(on)` POLD:120, `set_limits(person, company)` POLD:128. Bounds 0-1,000 and 0-100,000 |
| Rights | `_gate` POLD:38 needs `hr.group_hr_user`, **then** HR manager or platform administrator (POLD:32). A platform administrator without the HR right is refused, so `save_access` must check both |
| State | `get_desk` POLD:44 gives `ready` (an AI account exists for this company) and `published` |
| Effect | Sends a question and handbook extracts to the company's AI service. The switch can be turned on when `ready` is false; the service does not refuse |
| Screen | Home, "Policies" (lens `policies`, HR officers only). The same fields are also on the original settings form |
### 1.5 Who answers staff questions (CM-03)
`pb_ask_hr_owner_id`, stored per company in a parameter (`pb_ask_hr/models/ticket.py:67`). Service `pb_save_section('ask_hr', {'pb_ask_hr_owner_id': id or False}, in_place=True)`; it refuses an inactive or outside user, or one without this company (NAT:153). Empty = the HR team's shared queue. The read returns `{id, display_name}`, not an id. **One person, no backup, no team.** Applies to new questions. Screen: Home menu settings, "Who answers staff questions?".
### 1.6 Suppliers and agreements (WS-21, WS-22)
| | Supplier `pb.vendor` | Agreement `pb.vendor.agreement` |
|---|---|---|
| Service | `pb.vendors.save_vendor(vals)` VEND:479 | `save_agreement(vals)` VEND:512, `attach` :556, `renew_agreement` :545 |
| Needs | Name; a responsible Payobook user (required field) | Supplier, what it covers, end date |
| Takes | Type, contact name / email / phone, team, responsible user, country, notes (`_clean_vendor`) | Start, end, renewal date, value, note. **Silently ignores a currency** |
| Unique | Name + company (`pb_vendor.py:91`) | None |
| Rights | Vendor team or platform administrator (VEND:85). The Tenant administrator **has** this ability. No delete right: undo means `active = False` | Same |
| Screen | Settings › Vendors (`pb_vendor_access.action_pb_vendors_board`) | Same |

"What they may see" is not a supplier field. Agency access is given by a role or the agency portal.
### 1.7 Personal details from a sheet (IN-07)
`res.company.pb_records_sheet_details_now`, label "Personal details from a sheet apply without approval", **on by default** (RAPP:1271).

| | Fact |
|---|---|
| Service | `pb.updates.desk.set_details_now(on)` LANE:260; read `get_details_now` LANE:249 returns `on`, `can_set`, `route`, `company` |
| Rights | Read right on the records desk, then approval settings (`biz_approval_workflow.group_approval_config`) or platform administrator (LANE:30). On refusal it returns `{'ok': False, 'msg'}` and **does not raise** |
| Meaning | Job titles, phone numbers and similar change at once. Pay and bank details keep their own rules (`updates_desk.js:1632-1641`) |
| Limit | Works only with the shipped record route or "No approval needed" (RAPP `_details_go_now`). With the company's own route (`route == 'custom'`) the switch changes nothing |
| Screen | Updates (`pb_updates.action_pb_updates_desk`) |
### 1.8 Connected systems and their schedule (IN-01 to IN-05)
`hr.integration.connector`. Write right: formula administrator (`ir.model.access.csv:11`), which the Tenant administrator has.

| | Fact |
|---|---|
| Direction | Payobook **only fetches**. No setting sends pay totals out |
| Safe place for keys | "Connect an HR system" (`pb_integrations.action_pb_integration_onboarding`). Key fields are platform-only and never returned |
| Schedule fields | `cron_pull_enabled` (off), `sync_frequency` (day / week / month on a day / month end), `sync_weekday`, `sync_day_of_month` 1-28 (5), `sync_time` (2.0), on the company's clock (CRON:~58-135) |
| Record update | `cron_writeback_enabled` (off): the other system overwrites staff, contract and **bank** records every time |
| Service | `pb.import.connector.cockpit.set_schedule(connector_id, enabled, writeback, schedule)` COCK:254. **Drops bad values silently** and returns `ok: False` instead of raising |
| Approval | A change of **when** is held under process `mappings` (AP-31) if the company's route has steps (MAPA:245-280). The shipped route has one: the payroll manager (MAPA:208-221) |

**Held-save trap.** If a pack switches the fetch on and sets a new time in one call, the time is held and the switch is saved. `sync_next_run` then stays empty, and empty counts as due (CRON:~140-150, ~366-388). The fetch therefore runs **within the hour, on the old schedule**, while the answer looks saved.

Matching, conversion and source order (IN-03, 04, 05) live in Integrations › Mapping and the formula screens. S5 already gave IN-05's fact to PY-13.
### 1.9 Reports, alerts and planning (IN-08 to IN-14, NS-21)
| Fact | Setting | Why no pack |
|---|---|---|
| Saved report | `pb.report.builder.save_report(name, spec, shared)` | The report **belongs to whoever saves it** and needs a full column layout |
| Scheduled report | `schedule_save(view_id, vals)` (`pb_explorer_schedule.py:570`): daily to monthly, day 1-28, named people | Needs a view owned by the same person. **Sends email** |
| Summary email (NS-21) | Original summary-email settings; the email debrand module switches its default off (`biz_mail_debrand/models/res_config_settings.py:68`) | Same wish as IN-09 |
| Payroll change alert | `pb_review_change_pct` = PY-12 | One number, shown on the pay run, no email |
| `payroll.analytics.settings` (the bank names it for IN-10) | Fields exist, with **no screen and no reader found** | A dead setting. Remove it from the bank |
| Staffing needs | `pb.workforce.capability`, `pb.workforce.role`, demand plans | Records typed in by a planner |
| Planning assumptions | `pb.decision.room.save_assumptions(vals)` ROOM:1174, planning lead or platform administrator; bounds in `EDIT_FORM` ASSM:67-93 | See below |
| Plan limits | `wfp.budget.guardrail` in the old planning module, which `pb_pay_retire.py` prepares to remove; its successor `pb.pay.review.limit` has no screen (S5 facts 1.9) | Never save into a module being retired |
| Pay rises to model | `wfp.merit.matrix`, `wfp.increase.rule` (same old module); live version = pay-rise guide, PY-26 | Same |

**Planning trap.** Thirteen of the assumptions are country rules (`RULE_FIELDS`, `pb_decision_ruleset.py:73`). Writing any one switches `use_country_rules` off for **all** of them (ROOM:~1240). "Workdays", "extras" and "hiring cost" from the hint are all in that group. "People who leave in a year (%)" (0-80, default 12) is not, and is used only when a planner switches leavers on.
### 1.10 Announcements, calendars, processes, conduct, policies (CM)
| Key | Setting | Service and rights |
|---|---|---|
| CM-01 | `pb.hr.comm.template`: name, order, subject, text, pictures, company, active. Nothing supplied | No service. Officers create and edit, heads delete (`ir.model.access.csv:6-9`). Screen: Home menu settings |
| CM-02 | `pb.hr.comm.default`: **one person per company**, plus a note. Must be able to open that company. Empty = the HR lead (`responsible.py:72-125`) | No service. Heads and administrators only. A default, not a permission |
| CM-04 | Google or Microsoft app: id, secret, paused | `save_provider_configuration` (`shared_calendar.py`), **platform administrator**, needs the secret |
| CM-05 | Each person connects their own calendar | Personal consent. Nobody can do it for them |
| CM-06, 07, 08 | Workflow Studio: `create_workflow`, `save_draft`, `publish`, `activate`, stages | A design tool. `pb_lifecycle.action_pb_workflow_studio` |
| CM-09 | `pb.conduct.reason` (name, order, company), country notes, letter wording | No service. Head of conduct only. Country notes are **empty on purpose**: an adviser must supply them (`conduct_setup.py`) |
| CM-10 | `pb.policy.document` | `upload` POLD:143 (PDF, Word, text, 10 MB), `set_published` :173. Audience = departments, set on the document, not by the service |
### 1.11 Menus, roles, lists, history, dashboards
| Key | Setting | Note |
|---|---|---|
| WS-18 | `set_screen_roles`, `set_screen_flags`, `reorder_screens` (`pb_access_facade.py:2062, 2127, 2155`) | Order is for everyone, not per role. A mistake hides or opens screens |
| WS-19 | `grant` :254, `delegate` :533 (temporary, needs an end date) | Access. Approval cover is AR-04 |
| WS-20 | `pb.access.profile`: owner, review date, automatic department (`studio_models.py:38-51`), saved by a request (`studio_submit_profile` :321) | An automatic department **gives access** to everybody in it |
| WS-24 | `pb.list.layout`, one per list and company; `pb.filter.view.pbf_columns_save(screen, columns, scope='company')` FVIEW:159; undo `pbf_columns_reset` :196 | Platform administrator only. Column keys exist only in each screen's own code, so the server cannot check them. Width is not stored |
| WS-23 | `biz.audit.rule` | Platform administrator only; technical field names; applies to **all** companies. Turning one off weakens control |
| WS-25 | `dashboard.tile.config` in `payroll_analytics_approval` | Older dashboards. No screen found; two Indonesia records in data |
### 1.12 Original application settings (NS)
NS-13, 14, 15, 16, 17, 21, 22, 23, 24, 26, 27, 28 and 31 point to the original settings screens, opened by a platform administrator from Settings › "Need a setting not shown above?". Those modules are **not in this repository**. Most need an outside account and a key. The one clean Payobook service in the group is the phone app name: `pb.settings.save_phone_app('name', text)` INP:90, Tenant administrator allowed. The product name is already CO-05.

## 2. All 65 questions
Verdicts: **A** maps to a setting with a save service. **A\*** same, but only a platform administrator may use it today. **B** maps, but has no service or needs the platform team or an approval. **C** duplicate. **D** no setting, or stays with the implementer or platform team. **E** file, credentials or personal data. **Hide** = not shown to clients, kept for the administrator.
### 2.1 Connected systems and reports (all in MQ)
| Key | Line | Question (short) | Shape; hint | Verdict | Setting, and what is honest |
|---|---|---|---|---|---|
| IN-07 | 1680 | Routine sheet changes straight away? | choice | **A** | `set_details_now` (1.7). Yes = today's default |
| IN-02 | 1608 | When should each connection run? | rules; Connection, Action, How often, Day, Local time | **B** | `set_schedule` (1.8). Needs a connected system; often held for approval. Safe: when, for an existing connection. Never the record update |
| IN-12 | 1751 | Planning assumptions | rules; Company or region, Workdays, Pay and extras, Hiring, People leaving, Cost | **B** | Only "People leaving" is safe (1.9) |
| IN-05 | 1655 | Two sources, same pay value | rules; Pay item, Preferred source, If missing, Is zero allowed, Who checks | **C** | PY-13 (MQ:478) |
| IN-10 | 1721 | Payroll change alerts | rules; Pay item, Change, Report or email, Recipients | **C** | PY-12 (MQ:467). No per-item alert, no email |
| IN-15 | 1797 | Accounting, payroll, bank layouts | file | **C** | PY-17, PY-18, PY-23, IN-08 |
| NS-21 | 1931 | Scheduled summary emails | list; Report, Recipients, How often, Figures | **C**, hide | IN-09 |
| IN-01 | 1592 | Which systems connect | list; System, Company, Country, Send or receive, Owner, Information | **D** | Implementer, Integrations. Payobook only receives |
| IN-03 | 1623 | Where records are in each file | list; Source, Information, Sheet, Heading row, First record, Staff identifier | **D** | Implementer, Integrations › Mapping |
| IN-04 | 1639 | Match and convert values | list; Source column, Destination, Format, How to match, If missing, Conversion | **D** | Implementer, Integrations › Mapping |
| IN-08 | 1690 | Reports ready to open | list; Report, Numbers, Filters, Grouping, Readers, Owner | **D** | Implementer, Insights |
| IN-09 | 1706 | Who receives each report | rules; Report, Recipients, Day, How often, Format | **D** | Implementer, after IN-08. Sends email |
| IN-11 | 1735 | Staffing needs and skills | list; Role, Site, Skills, People needed, Dates, Expected pay | **D** | Planner, People › Plan |
| IN-13 | 1767 | Plan limits | rules; Team or grade, Limit, Warning or stop, Approval steps | **D**, hide | No current screen (1.9) |
| IN-14 | 1781 | Pay rises to model | rules; Team, Rating, Range, Rise, Start, Who qualifies | **D**, hide | A planning exercise. PY-26 owns the live guide |
| NS-16 | 1870 | Public site and languages | list; Site, Address, Company, Icon, Languages, First language, Shared sign-in | **D**, hide | Platform team (web address) |
| NS-17 | 1887 | Notices and analytics | list; Notice, Outside services, Shared picture, Search, Visitor statistics | **D**, hide | Platform team. A legal choice |
| NS-23 | 1945 | Check a visitor is a person | list; Check to use, When, Person | **D**, hide | Platform team. Needs a key |
| NS-28 | 1958 | Delivery of large files | list; Use a delivery service, Address, Files | **D**, hide | Platform team. DNS |
| IN-06 | 1670 | Columns in import and update sheets | file | **E** | Updates remembers each file's layout. Headings only, made-up row |

**Count: A 1, B 2, C 4, D 12, E 1 = 20. Hide 7.**
### 2.2 Your workspace (WS, IN-16 and NS in QX; CM and OP in MQ)
| Key | Line | Question (short) | Shape; hint | Verdict | Setting, and what is honest |
|---|---|---|---|---|---|
| WS-16 | 182 | What may PayAI do? | choice | **A\*** | 1.3. Ask "look" and "prepare" only |
| CM-03 | 1489 | Who answers staff questions? | list; Team or person, Name, Backup | **A\*** | 1.5. One person or the HR queue. No backup |
| WS-17 | 193 | Policy questions and limits | rules | **A** | 1.4. HR manager |
| WS-21 | 250 | Suppliers and agencies | list; Service, Countries, Contact, Internal owner, Allowed access | **A** | 1.6. **The hint has no supplier name.** "Allowed access" has no home |
| WS-22 | 265 | Supplier agreements | list; dates, value, file | **B** | 1.6. Currency not accepted; the supplier must exist first |
| WS-24 | 292 | Columns everyone sees | list; screen, columns, order, width, company | **B** | 1.11. A pack could only copy a layout somebody already set on the screen |
| CM-01 | 1460 | Announcement templates | list; Template, Subject, Text, Pictures, Order, Company | **B** | Needs a service. Safe: name, subject, plain text, for this company. Never sends |
| CM-02 | 1476 | Who writes announcements | list; Person, Company, Note | **B** | Needs a service. One person, this company. It names a default owner, not a right |
| CM-09 | 1568 | Conduct reasons and letters | list; Reason, Country guidance, Steps, Letter | **B** | Safe: reason names only. Guidance and letters come from the client's adviser |
| WS-14 | 153 | Example people for training? | choice | **C**, hide | AP-10 (QX:1702, already hidden). No separate training workspace exists |
| NS-14 | 1406 | Email accounts and domain | list | **C**, hide | WS-10 and WS-11 |
| NS-15 | 1421 | Sign-in service, app name, layout | list | **C**, hide | WS-08, CO-05, PE-12 |
| CM-07 | 1544 | Who does each step, if late | path | **C** | CM-06: the same design in Workflow Studio |
| CM-08 | 1554 | Team and hours per stage | rules; Stage, When, Team, Hours | **C** | CM-06 |
| WS-01 | 3 | Short web address | words | **D** | Platform team |
| WS-02 | 13 | Own web address | list | **D** | Platform team. DNS and certificate |
| WS-03 | 25 | Who looks after the workspace | list; name, work email, backup | **D** | Platform team. Personal data. Never creates a sign-in |
| WS-04 | 37 | Parts, plan, people | list | **D** | Platform team. A contract matter |
| WS-05 | 50 | Who receives the bills | words | **D** | Platform team |
| WS-06 | 60 | Start date | words | **D** | No setting. Implementer |
| WS-07 | 70 | How far back | list; area, first period, source, owner | **D** | Implementer. Updates and opening balances |
| WS-08 | 84 | How people sign in | choice | **D** | Platform team. Security |
| WS-09 | 95 | Zoho region and domains | list | **D** | Platform team. Security. Only the region and domains, never the keys |
| WS-10 | 109 | Sender address and name | words | **D** | Client IT with the platform team. No sender-name setting |
| WS-12 | 131 | Password reset message | file | **D** | Platform team. Security message |
| WS-13 | 142 | May support ask for access? | choice | **D** | The client's own switch on "Support access". Never saved for them |
| WS-15 | 164 | AI service and tasks | list | **D**, hide | Platform team. No "only this team" or "only these notes" setting |
| WS-18 | 206 | Menus per role, and order | list | **D**, hide | Implementer, after launch, Settings › Roles |
| WS-19 | 219 | Who needs which role | list; person, role, company, dates, reason, cover | **D** | Implementer or access team, Roles. **Remove the adapter** |
| WS-20 | 235 | Role owners and review dates | list | **D**, hide | Access team, Roles |
| WS-23 | 279 | Change history | list | **D**, hide | Platform team. Never switch tracking off from an answer |
| WS-25 | 306 | Shortcuts per country | list | **D**, hide | Older dashboards only |
| CM-04 | 1502 | Calendar services allowed | list; Service, Connect or pause, Person | **D** | Platform administrator. Needs a secret |
| CM-05 | 1515 | Who connects a calendar | list; Person, Service | **D** | Each person, Calendar. No setting |
| CM-06 | 1527 | Processes with own forms | list; 7 cells | **D** | Implementer, Workflow Studio |
| IN-16 | 1235 | Anything we did not ask | words | **D** | Keep as it is (0.4) |
| NS-13 | 1393 | Invitations, resets, extra code | rules | **D**, hide | Platform team and access team. Saving signs people out |
| NS-22 | 1449 | Outside chat, calls, documents | list | **D**, hide | Platform team |
| NS-24 | 1463 | Address, location, pictures | list | **D**, hide | Platform team. Needs keys |
| NS-26 | 1488 | Outside tools on portal accounts | choice | **D**, hide | Platform team. Opens a new way in |
| NS-27 | 1499 | Import, texts, mail add-in | choice | **D**, hide | Platform team. One Yes for three things |
| NS-31 | 1521 | Completion animation | choice | **D**, hide | Cosmetic, original settings |
| OP-24 | 2256 | Evidence for the checks | list; Area, Past data or test cases, Period, Who signs off | **D** | The Checks page already asks for the file and sign-off |
| WS-11 | 120 | Own mail service? | choice | **E** | Credentials. Client IT types them in Settings › Outgoing email |
| CM-10 | 1582 | Policy documents | file | **E** | HR uploads in Home › Policies and publishes there |

**Count: A 4 (two of them A\*), B 5, C 5, D 29, E 2 = 45. Hide 14.**

**Stage total: A 5, B 7, C 9, D 41, E 3 = 65. Hide 21.**
### 2.3 Security questions: who must own them
| Question | Platform team only, not even the Tenant administrator | Hide |
|---|---|---|
| WS-01, 02 (addresses, DNS), WS-04, 05 (plan, bills) | Yes | No: the client must tell us the wish |
| WS-08, 09, NS-15 (sign-in service) | Yes: needs `base.group_system` | NS-15 only |
| WS-15 (AI provider) | Yes in practice; an AI administrator role exists but is not a Tenant administrator ability | Yes |
| WS-23 (change history), NS-26 (portal keys), NS-16, 17, 23, 28, NS-22, 24, 27 | Yes | Yes |
| NS-13: reset and invitation part | Yes | Yes |
| NS-13: two-step part | No: the client's access team, in person, on the Roles screen | Yes |
| WS-10, 11, 12, NS-14 (email) | No: the Tenant administrator may do WS-10 and 11 on the email screen | NS-14 only |
| WS-13 (support visits) | **The opposite: the client only**, never the platform team | No |
| WS-19, 20 (access) | No: the client's access team | WS-20 only |

## 3. Pack patterns
Four packs, two patterns.

| | P1 Company switches and values | P2 Named rows |
|---|---|---|
| Questions | WS-16 `payai_actions`, IN-07 `sheet_details`, WS-17 `policy_questions`, CM-03 `ask_hr_owner` | WS-21 `suppliers`. Later CM-01, CM-09 |
| Base | WS-16: `SettingsSwitches` TPK:757 with a shorter `fields` list. IN-07: `CompanyValues` TPK:524. WS-17: `ConditionalValues` TPK:330 + `CompanyValues`, off hides the limits. CM-03: `SettingsSwitches` plus a person cell using `approval_person` SA:51 | `Shifts` PK:635 ("undo removes only what it made") |
| Save | Section service; `set_details_now`; `set_switch` and `set_limits`; section service | `save_vendor`, one call per row |
| Row key | None | Supplier name in this company |
| Snapshot | The values owned, and `route` for IN-07 | Per touched row: id, old values, `active`; ids created |
| Undo | Save the old values. WS-17: switch and limits together, both calls inside one savepoint. CM-03: refuse if the former person is no longer active in this company | Old values back; a created row is switched off, never deleted. Refuse if the row was changed later, or an agreement was added to a created row |
| Company | Always `env.company` | `company_id` = this company |
### 3.1 Details per pack
| Pack | Shown to the client | Refuse | Asked later | Ticks (enforced on the server) |
|---|---|---|---|---|
| WS-16 | "May PayAI look things up for staff?" "May it prepare a change for a person to check?" | A payload with `decide` or the voice switch. "Prepare" without "look" | Module missing | Any switch going on: "This starts at once for everyone in {company}." If "decide" is already on: show it as fixed text, do not touch it |
| IN-07 | "Yes, change them straight away" / "No, ask for approval first" with the screen's own sentence about pay and bank details | Result `ok: False` must become a refusal. Refuse when `route == 'custom'`: "Your company has its own approval steps, so this choice changes nothing." | Module missing, or own route | Turning on from off: "Job titles, phone numbers and other personal details will change without approval." |
| WS-17 | On or off, then two whole numbers | Numbers outside the bounds; person limit above company limit (a pack rule; the service allows it). On while `ready` is false. No HR right | On while no AI account is ready, or no policy is published. "Off" can be saved at any time | On: "Questions and parts of your policies are sent to your company's AI service." 0: "Nobody can ask a question." |
| CM-03 | "The HR team's shared list" or one named person | Two matches, no match, support logins, a person without this company | Module missing; no staff sign-ins yet | "New questions from staff go to {name}. Older questions stay where they are." |
| WS-21 | Supplier name, what they do (real list of types), country, contact name, work email, who looks after them | No name; duplicate name; unknown owner; owner without a sign-in; anything typed under access | Module missing; no sign-ins yet | None for a new row. Changed row: show old and new |
### 3.2 What a pack in this stage must never do
- Give, copy or lend a role; create a sign-in; send an invitation (`create_user`, `send_invitation`, `grant`, `delegate`).
- Save an email server, AI connection, calendar app, Zoho value, two-step rule, reset rule or support switch.
- Switch on "decide", the voice switch, or a connection's record update.
- Send or schedule an email. Publish a policy document or a workflow.
- Take a password, key, secret or token in a cell.

## 4. Traps
### 4.1 Wording that promises too much
| Key | Now | Problem | Use instead |
|---|---|---|---|
| WS-10 | "Orchid Payroll" as sender name | No sender-name setting | Ask for the address only |
| WS-14 | "in our training workspace" | None exists; example people go into the real site | Hide |
| WS-15 | "Only the training team … only the notes they select" | No such limits | Hide |
| WS-16 | "make decisions for staff" | Offers what a set-up must not switch on | "May PayAI look things up or prepare changes for staff?" |
| WS-19 | "during the lead's two weeks away" | Dates are refused; cover for approvals is AR-04 | Permanent roles only, as a note |
| WS-21 | "The agency may see its own applicants" | Not a supplier setting | Drop, and drop "Allowed access" from the hint |
| WS-22 | "checks renewal 30 days before" | A renewal **date** only; no reminder was checked | "Renewal is due on 1 December" |
| WS-23 | Staff pay rates and bank instructions | Technical, whole database | Hide |
| CM-02 | "handles messages for all companies" | One person per company | Ask about this company |
| CM-03 | "The HR lead covers urgent questions" | No backup, no urgency | "Send new questions to our HR lead" |
| CM-04 | "who can turn each connection on" | Only a platform administrator | "Which calendar does your company use?" |
| CM-10 | "Limit the manager guide to team leads" | Audience is by department, not by job | Department example |
| IN-01, IN-02 | "Payobook sends approved wage totals", "Send payroll totals only after Finance approves" | Payobook only fetches | Drop the sending half |
| IN-07 | "A pay change needs payroll approval" | True, but it is not this switch | Say pay and bank details keep their own rules |
| IN-09 | "first workday of each month", "their own headcount report" | A day from 1 to 28; everyone gets the same view | "on day 1", drop "their own" |
| IN-10 | Total overtime above 20% for a site | Only take-home pay per person | Merge into PY-12 |
| NS-13 | "require a second sign-in code for payroll staff" | Works for office sign-ins only, not staff page logins | Hide |
### 4.2 Highest risk
1. **WS-19 can give access today.** One Confirm turns a client's typed name and role into a real permission. Remove first.
2. **WS-16 turns "look" on for every answer it saves.**
3. **IN-02 with a new time** can start a fetch within the hour on the old schedule (1.8), and "also update records" overwrites staff and bank details.
4. **Services that report failure without raising**: `set_details_now`, `set_schedule`. A pack that does not check `ok` shows a false success. `set_schedule` also ignores bad values.
5. **Silent losses**: `save_agreement` ignores the currency; planning numbers switch off all country rules.
6. **Lock-outs**: two-step sign-in and the support switch end live sessions.
7. **Whole-database settings**: Zoho, two-step, change history, original settings. On a site with several companies one client answer reaches all of them.
### 4.3 Wrong review links (`_manual_link` RV:101-137)
| Keys | Today | Correct |
|---|---|---|
| WS-01 to 06 | "Tenant Mission Control": absent on a client database | No link; the words "Payobook's platform team does this" |
| WS-07, IN-06, IN-07 | Settings | `pb_updates.action_pb_updates_desk` "Updates" |
| WS-13 | Settings | `pb_tenancy.action_support_access` "Support access" |
| WS-12 | Settings | Settings, `pb_lens: 'email'` |
| WS-14, WS-15, WS-16 | Settings (WS-16: its adapter's own link) | Settings, lens `demo_data`, `payai_providers`, `payai_can_act` |
| WS-17, CM-10 | Settings | Home, "Policies" |
| WS-18, WS-19, WS-20 | "Settings › Roles" (right) | Keep |
| WS-21, WS-22 | Settings | `pb_vendor_access.action_pb_vendors_board` "Vendors" |
| WS-23 | Settings | `pb_audit.action_pb_audit` "Audit & Compliance" |
| WS-24, WS-25, WS-05, OP-24, IN-16 | Settings | No link; for WS-24 "Open the list and choose Columns" |
| CM-01, 02, 03 | Settings | Home menu settings (`pb_home_hub.action_pb_home_hub`, `pb_lens: 'workspace_settings'`) |
| CM-04, CM-05 | Settings | `pb_hiring.action_shared_calendar` "Calendar" |
| CM-06, 07, 08 | Settings | `pb_lifecycle.action_pb_workflow_studio` |
| CM-09 | Settings | `pb_conduct.action_pb_conduct_board` |
| IN-01, IN-02 | Settings | `pb_integrations.action_pb_integrations` "Integrations" |
| IN-03, 04, 05 | Settings | Settings, `pb_lens: 'integrations'` (Mapping tab) |
| IN-08, 09, 10, NS-21 | Settings | `pb_insights_hub.action_pb_insights_hub`; IN-10 → Settings pay run review |
| IN-11 | Settings | `pb_people_hub.action_pb_people_hub` (Plan) |
| IN-12, 13, 14 | Settings | `pb_decision_room.action_pb_decision_room` |
| NS-13, 16, 17, 22, 23, 24, 26, 27, 28, 31 | Settings | Settings, "Need a setting not shown above?"; NS-13 also Roles |

Every link must first check that the action exists (`_live_topics` in `ongoing.py` already does this; the review page should too).
### 4.4 The same fact in two places
| Fact | Questions | Keep |
|---|---|---|
| Company AI use | WS-15, WS-16, WS-17 | WS-16 and WS-17 |
| Email sender | WS-10, WS-11, NS-14, LE-13 (training sender) | WS-10 as a note |
| App or product name | CO-05, NS-15, phone app name | CO-05 |
| Sign-in | WS-08, WS-09, NS-13, NS-15 | WS-08, WS-09 |
| Who gives access | WS-19, WS-20, WS-18, AP-50, CO-09 | WS-19 as a note, AP-50 |
| Cover | WS-19, AR-04, CM-02, CM-03 | AR-04 |
| Changes that need approval | IN-07, the approval question for record changes | IN-07 for the switch, the approval question for the route |
| Source order | IN-05, PY-13, NS-12 | PY-13 |
| Support visits | WS-13, AP-56 | Both: the switch, and who approves a visit |
| Policy documents | WS-17, CM-10 | CM-10 |
### 4.5 Secrets and personal data
**The masking does not know secrets.** Before an AI call, known names, capitalised names of two or more words, emails, Vietnamese-style phones, `#` numbers and runs of nine or more digits are replaced (RDR:140, RED `generic_scrub`). Nothing looks for passwords, keys, tokens, client secrets, server names or private web addresses. No question in either area warns against typing one, and no check refuses one.

| Question | What a client may type | Do |
|---|---|---|
| WS-09, WS-11, WS-15, CM-04, IN-01, NS-14, 15, 22, 23, 24, 28 | Keys, passwords, server details | One fixed line on the page: "Never type a password or key here. Your IT person enters it on the protected screen." Refuse an answer that looks like a key. Exclude these answers and their files from AI reading |
| WS-03, WS-05, WS-19, WS-21, CM-02, 03, 05 | Names, work emails, phones | Typed by a person, never filled by AI. A single first name is not masked (S6 facts 4.5) |
| IN-03, 04, 06, 15, CM-09, CM-10 files | Real staff rows, bank rows, conduct cases | Ask for headings and one made-up row. Exclude IN-06, IN-15 and CM-09 files from "Read everything" (`_inventory`, RD:119) |
| WS-08, 09, 13, 19, NS-13, 26 | A document saying "give Mira payroll access" | Add to the skip list RD:226 beside WS-19. A sentence in a file must never set access or security |

**Safe path for each kind of key**

| Key | Screen | Who |
|---|---|---|
| Connected system | "Connect an HR system" | Platform administrator (key fields) |
| Email password | Settings › Outgoing email | Tenant administrator |
| AI account | Settings, step "Which AI service does PayAI use?" | AI administrator |
| Zoho sign-in | Settings, step "Can people sign in with Zoho?" | Platform administrator |
| Google or Microsoft calendar | Calendar providers | Platform administrator |
| Signing, CV and message services | Hiring connections (stored encrypted) | Hiring administrators |
### 4.6 Brand and customer names
- A pattern search of the owning modules in this repository found **no user-visible "Odoo" string** in these areas. Hits were comments only.
- The original settings (1.12) are outside this repository. **Not checked**; assume the original words may show and do not link a client there.
- No customer name in either question file; "Orchid" and "Mira Vale" are made up.
- "Platform administrator", "Tenant" and "OAuth" appear on real screens but are not easy English. Do not copy them into client text.
### 4.7 Small
- `payai_can_act` has four fields; `SettingsSwitches.fields` returns all of `SECTIONS[ref]` (TPK:761). Override `fields`, or a two-key payload fails the "all fields" checks.
- `pb_read_section('ask_hr')` returns `{id, display_name}`; compare ids only.
- The bank names `pb.support.access`, `payroll.analytics.settings` and `wfp.*` as targets. Correct those rows.

## 5. Tests to copy
| For | File |
|---|---|
| Section round trip, other company untouched: Ask HR, PayAI | `pb_settings/tests/test_settings_inline.py:80, :90, :126` |
| Secrets never read back | `pb_settings/tests/test_settings_inline.py:103`, `test_settings_inplace.py:79, :101` |
| Ask HR owner behaviour | `pb_ask_hr/tests/test_ask_hr.py:150, :171` |
| Policy questions: off by default, limits, rights, one company | `pb_me_payai/tests/test_policy_answer.py:31, :121, :175, :225` |
| Sheet switch, rights, own route | `pb_updates/tests/test_updates_p3a.py:~264-290` |
| Company columns | `pb_form_studio_lists/tests/test_lists.py:144` |
| Schedule limits and restamp | `pb_hr_payroll_formula/tests/test_sc2_sync_schedule.py:113, :151, :175` |
| Planning bounds and country switch | `pb_decision_room/tests/test_decision_room.py:273, :316, :336` |
| Pack round trip, conditional, shared | `pb_client_setup/tests/test_time_packs.py:105, :362, :370` |
| Analyst can read, administrator cannot borrow rights | `pb_client_setup/tests/test_time_packs.py:269, :388` |
| Old WS-19 behaviour to retire | `pb_client_setup/tests/test_review.py:168` |

No test of `save_vendor` or `save_agreement` was found in `pb_vendor_access/tests`; write them with WS-21.

**New tests every pack needs:** no email queued, no user created, no permission group changed on any user, "decide" and voice untouched, and a typed key refused.

## 6. Recommended split
| Order | Task | Contents | Risk |
|---|---|---|---|
| 1 | **T1 Safety and clean-up** | Remove the WS-19 `Access` adapter (old answers must stay readable, and requests already waiting must still finish). Add the "never type a key" line and refusal. Extend the AI skip list (4.5). Fix links (4.3). Reword (4.1). Hide the 21 questions. Merge IN-05 → PY-13, IN-10 → PY-12, IN-15 → PY-17, CM-07 and CM-08 → CM-06. Bank, check scripts, migration | Low |
| 2 | **T2 `payai_actions`** (WS-16) and **`sheet_details`** (IN-07) | Two small switch packs. Retire the `Section` mapping for WS-16 | Low |
| 3 | **T3 `ask_hr_owner`** (CM-03) and **`policy_questions`** (WS-17) | Adds the person cell to the company-values base; two-right check | Low to medium |
| 4 | **T4 `suppliers`** (WS-21) | Rows with undo; hint changed to start with "Supplier name" | Low to medium |
| 5 | Screens, translations, browser and phone checks | Reuse the stage 2 to 4 table | Medium |

**Leave out of this stage**

| What | Why |
|---|---|
| IN-02 | Needs the "waiting for approval" state and a guard against the early fetch (1.8) |
| IN-12 | One safe number, used only in a planning screen |
| WS-22, CM-01, CM-02, CM-09 | Need new services, and are quick on their own screens |
| WS-24 | The server cannot check column names |
| WS-13 | The client must press it themselves |
| WS-08 to 12, 15, 23, NS-13 | Security. People do these on the protected screens |
| WS-18, 19, 20 | Access |
| Everything C, D, E | Section 2 |

Net result: five questions become guided (WS-16, WS-17, WS-21, CM-03, IN-07), five merge away, 21 are hidden, and one unsafe save is removed.
### Owner decisions
| # | Question | Recommendation |
|---|---|---|
| Q1 | Today a client's typed answer can give a person a role with one Confirm. Stop this and let the access team do it on the Roles screen? | Yes, first |
| Q2 | "What PayAI may do" and "Who answers staff questions" can be changed only by Payobook, not by the client's own administrator. Open these two to the client's administrator? | Yes, as a separate small change. Until then Payobook confirms them |
| Q3 | PayAI making decisions for staff: leave it out of set-up completely? | Yes. The client can switch it on later, on purpose |
| Q4 | Hide the 21 technical questions from clients and let Payobook handle them? | Yes |
| Q5 | Should support visits stay the client's own switch, with set-up showing only a link? | Yes |
| Q6 | Clients may ask Payobook to send pay totals to their accounts system. It cannot do that automatically today. Remove the example and tell them early? | Yes |
| Q7 | Emails cannot show a name such as "Orchid Payroll" today. Remove the promise, or build it? | Remove now. A small job later |
| Q8 | An alert email when a site's overtime jumps does not exist. Keep only the take-home pay check? | Yes for now |

## 7. Not verified
- Nothing was run: no server, no tests, no screens opened. No live database was read, so real switch values, installed modules and approval routes are unknown.
- The original settings behind the NS questions are not in this repository. Their fields come from the question bank, and their visible words were not read.
- The Home "Policies" link key, and whether `pb_lens: 'policies'` opens it directly.
- Whether a renewal date on an agreement sends a reminder.
- Whether the shipped `mappings` route is present on each live company; it is laid when a company is created or the module is upgraded.
- That a held schedule leads to a fetch within the hour: inferred from two pieces of code, not observed.
- `payroll.analytics.settings` and `dashboard.tile.config`: "no screen" rests on searches of views, actions and code.
- Whether the old planning module is still installed on any live site.
- Notification preferences, onboarding tips, staff page sections and attendance machine connectors: no question in these two areas asks about them, so they were only located, not studied. Clocks belong to WF-23.
- Vietnamese and Indonesian wording of these questions; only English was read.
