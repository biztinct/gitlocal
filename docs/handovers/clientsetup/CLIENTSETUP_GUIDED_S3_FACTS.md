# Stage 3 facts: the 65 approval questions (AP-01 … AP-65)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s3`, HEAD `d2277865b`. Nothing was run, so runtime behaviour is read from code, not observed. Section 9 lists what is not verified.

**File short names** (paths relative to the worktree)

| Short | File |
|---|---|
| SA / PK / RV / QE | `pb_client_setup/models/setting_adapters.py` / `packs.py` / `review.py` / `question_editor.py` |
| ANS / CTL / VW | `pb_client_setup/models/answers.py` / `controllers/answers.py` / `views/answers.xml` |
| QX / QM | `pb_client_setup/data/questions.xml` / `more_questions.xml` |
| ENG / DEF / PROC / BIND / WFL / RESP / DELEG / SEED / SHIM / PROP / ADP | `biz_approval_workflow/models/` `engine.py` / `definition.py` / `process.py` / `binding.py` / `workflow.py` / `responsibility.py` / `delegation.py` / `seed_helper.py` / `chain_shim.py` / `proposal.py` / `adapter.py` |
| MX / CSEED / RAILS | `pb_approval_config/models/` `matrix_facade.py` / `seed.py` / `setup_rails.py` |

**Words.** A *request type* is a `biz.approval.process` row. A *route* is a `biz.approval.workflow` with one published version. A *binding* says which route a request type follows in a company. A *responsibility* is a `biz.approval.role`, with a holder per company.

## 0. Common facts (read first)

### 0.1 How an AP question is saved today

- `adapter_key=approval_path` does nothing. No pack has that name (`pack_for` PK:22), so `adapter_for` (SA:887) falls through to `Approval` for **any** question with a `process_key`. AP-27 is the exception (`leave_approval`).
- **Client sees:** "Put the steps in the order people check the request.", an "Add a step" list, and "Make all the same as Time off" (VW:245-256). Step choices (QE:23): Their manager, Manager's manager, A role, A person, Only above an amount. Names, amounts and currency are typed as text.
- **Payload:** `{'rows': [{kind, name, amount, currency}]}` (QE:93-111).
- **Admin sees:** the row must be accepted, then updated. Edit fields RV:67-71. Only the "before" text is shown; there is no undo and no read-back for these rows.
- **Save:** RV:627 `adapter.apply(payload)` → `Approval._save` (SA:582): `get_workflow` (makes a draft) → `save_draft` → `publish`. Returns `[workflow id, version id]`.
- **Permission:** `_require_publish` in the engine. `base.group_system` implies it (`biz_approval_workflow_groups.xml:75-77`), so the review administrator passes.
- **Where the row links:** `Approval.action` = the Matrix, with no request type in the context.

### 0.2 What is wrong with it

| # | Fact | Where |
|---|---|---|
| 1 | **Most simple answers cannot be saved.** RV:627 passes no confirmations, and `publish` refuses while any warning is unconfirmed. One approver always warns (`single_person`). So do a responsibility with no backup, a gap in any part of the business, and safeguards with independence off. | SA:582, ENG:1184, DEF:508, ENG:967-1052 |
| 2 | Only a route with two or more deciders and no other warning saves. That is what the one passing test uses (two named people). | `pb_client_setup/tests/test_review.py:75` |
| 3 | "No approval needed" cannot be said | QE:23 |
| 4 | "Above an amount" always writes the fact `amount`. Many types have no such fact (section 3). Where a type declares other facts the draft is refused. Where a type declares **no facts at all**, it passes and the approver is never asked. | SA:556, DEF:530 |
| 5 | "Above" means more than (`gt`), and the amount must follow at least two steps | SA:549-556 |
| 6 | A role is matched by its exact **name**, which is translated. An answer typed in one language can fail in another. | SA:538, `biz_approval_workflow/models/role.py:18` |
| 7 | All steps are replaced and tiers are switched off, with no notice. Conditions, "tell" steps, review steps and slots in the current route are lost. | SA:570-574 |
| 8 | Refused when the type is not connected, a draft is unfinished, or the route serves more than one binding | SA:582-592 |
| 9 | Questions are shown when the request type **exists in the catalogue**, not when it is connected. The catalogue ships rows for modules that may not be installed, so a client can be asked something that can never be saved. | `plan.py:46-56`; `pb_approval_config/data/processes.xml` |

### 0.3 "Make all the same as Time off" (ANS:510-545)

Copies the leave steps to every other request question for that person, except skipped, passed or delegated ones.
- It overwrites answers already given, and copies "their manager" to types that have no manager.
- `head` has no responsibility behind it (`TEAM_ROLES` is only hr and payroll, `pb_leave_setup/models/leave_path.py:103`). It is copied as a role named after the label, which `_who` can never match.
- The test locks this in (`pb_client_setup/tests/test_answers.py:212`), so a new payload must update both.

## 1. The engine

### 1.1 Models

| Model | Key facts |
|---|---|
| `biz.approval.process` PROC:56 | key, name (translated), money, connected (computed PROC:218), covered_by_key, bulk settings. **One set per database, not per company.** 66 rows: 65 AP + `remote_work`. |
| `biz.approval.binding` BIND:19 | company, process, scope_key ('' = whole company, `division:<id>`, `scheme:<id>`), kind_key, workflow, mode follow / pin / paused, dates, revision. No two may tie (BIND:51); the route must be the same company's (BIND:82). |
| `biz.approval.workflow` WFL:16 | name, company, process, owner, managed_by (set when another screen owns it) |
| `…workflow.version` WFL:92 | draft / published / superseded / archived ("Draft / In use / Replaced / Put away"); `definition` JSON; confirmations; draft_revision lock. A published version can never be edited or deleted. |
| `biz.approval.role` | global catalogue; `is_pool`, `fallback_to_company` |
| `biz.approval.responsibility` RESP:16 | per company, role and scope: holder, one backup, or a pool of people; dates |
| `biz.approval.delegation` DELEG:16 | cover: from, to (required), reason (required), which responsibilities. No chains, no delete, only stop early. |

### 1.2 What a step can be

| Part | Values | Where |
|---|---|---|
| Kind | review, approve, joint (everyone), any (one of), notify (tell only), fast (no approval; must stand alone) | DEF:27, :479 |
| Who | manager, skip (manager's manager), role (company / area / grouping), people, team, country, preparer (tell only), adapter slot | DEF:31; labels DEF:139-176 |
| Limit, one step | `condition {fact, op, value}`; the fact must be declared by the type, and numeric operators need decimal, int or percent | DEF:41-45, :530 |
| Limit, whole route | `tiers {enabled, fact}` + `min_amount` per step; **at or above** | DEF:190, :466 |
| Safeguards | independent (default on), repeated person, evidence, due (none / working days / calendar day / per request), late (remind 1 day, escalate 2 days, reassign off) | DEF:52-60 |
| Bounds | joint needs 2 people or a pool; any needs a pool or team; "their manager" needs `manager_mode`. No maximum number of steps. | DEF:435-457 |

### 1.3 Services (`pb.approval.matrix`)

| Need | Method | Line |
|---|---|---|
| Read the list and its statuses | `get_matrix` | MX:287, row :332 |
| Open a route. **Creates a draft just by opening.** | `get_workflow` | MX:465 |
| Save / publish a draft | `save_draft` / `publish` | MX:770 / :1123 |
| Difference, requests waiting, warnings | `publication_preview` | MX:1048 |
| Check a definition **without** a draft | `engine._validate_definition_for_publish(workflow, definition)` | ENG:967; test `test_publish.py:48` |
| Try an example, from a version or an unsaved definition | `engine.preview(version_or_definition, ctx)` | ENG:228 |
| Holder and backup / cover | `set_responsibility`, `clear_responsibility` / `set_delegation`, `end_delegation` | MX:1659, :1778 / :1913, :1948 |
| No approval needed, with undo note | `bulk_no_approval_preview`, `set_no_approval_bulk`, `undo_no_approval_bulk` | MX:2013, :2046, :2140 |
| A different route for one part of the business | `get_scheme_panel`, `set_scheme_binding` (always writes kind `any`, MX:2349) | MX:2193, :2289 |

`matrix._company()` (MX:204) defaults to the **user's** company, not `env.company`. Always pass `company_id` where the method takes one.

### 1.4 Draft, publish, requests in flight

- New requests pin the published version when they are sent (ENG:1232). A later publish does not touch them.
- Only a **blocked** request with no decision can be moved to the new route, and only by an approvals admin (ENG:2015-2027).
- Replacing a holder does affect waiting requests: people added to a pool join them (RESP:113 → ENG:2223), and stuck requests are retried hourly (ENG:2188).
- Every warning code must be confirmed: `fast_lane, notify_only_route, single_person, money_single_person, independence_off, coverage_not_run, coverage_gap:<scope>, no_backup:<step>`.

### 1.5 Screens and permissions

| Screen | Action | Title on screen |
|---|---|---|
| Routes | `pb_approval_config.action_pb_approval_matrix` | **"Approval Matrix"** (`actions.xml:19`, `matrix_room.js:70`). The adapter label says "Settings › Approvals" (SA:521). |
| Requests | `pb_approval_config.action_pb_approval_inbox` | "Approvals" |

- **The Matrix can open one route:** action `params` `process_key`, `workflow_id`, or `tab: 'people'` + `role_key` (`matrix_room.js:67, 106-119`). These are `params`, not `context`. Today's review link sends neither. Opening a route this way creates a draft (MX:465), which then blocks our own save (0.2 row 8).
- Groups: take part / set up / publish / look after / read the trail. Setting up is `_require_config`; publishing is `_require_publish`.
- Rails: `tenant` and the platform-owner responsibility are platform-only (RAILS:45-47), though system administrators count as platform (RAILS:56).

### 1.6 Seeding

A new company gets a default route for every connected type (CSEED:201, :319, :368) and first holders taken from security groups (`fill_role_from_group` SEED:111). So "nothing set" is unusual; the normal case is "a default is in use".

## 2. Request types and what they follow

### 2.1 All are "engine", except:

| Type | Really follows | Where |
|---|---|---|
| `reopen` | the pay run route | `pb_payruns/models/approval_seed.py:114` |
| `retro` | the past-pay-loads route | `pb_hr_payroll_formula/models/payroll_import_approval.py:417` |
| `hiring_jd` | the hiring request. Route retired; key is None. | `pb_hiring/models/jd_approval.py:28`; migration `19.0.2.2.0/post-10_request_facet.py:185` |
| `bankchange` | `records_bank` for every new request | `pb_bank_ocr/models/pb_bank_self_service.py:88`; PROC:43-46 |
| `hiring_cover` | engine route whose "manager" step is a hiring setting | 2.3 |

### 2.2 What happens with no route (adoption)

| Group | No active binding means | Types |
|---|---|---|
| Chain (`register_chain`, SHIM:63) | falls back to the **old hard-coded ladder** (`_engine_managed` SHIM:295). A broken binding does not fall back. | assets, correction, bankchange, trip, awards, extension, goal_set, goal_change, hiring_offer, hiring_request, hiring_cover, hr_comm_post, loan, me_details, me_certificate, expense, master, resign, orgplan, paychange, payreview, recognition, training_claim, training_delay, training_request, tripadvance |
| Same idea, own check | old approval still works | overtime (`overtime_request_approval.py:58`), leave (`hr_leave_approval.py:135`) |
| Hooked into an ordinary save | **the change goes through unchecked** (`route_mode()=='none'`, PROP:194) | mappings, fx, statutory (Vietnam gates), newhire, schememap, contract through Pay Builder, pay policy |
| Direct submit | refused: "There is no approval set up for this yet" | the rest |
| Support access | the link works without asking | support (`pb_tenancy/models/support_approval.py:163`) |

So a pack must **never archive a binding** to mean "no approval". Use the no-approval route.

Other switches: `pb_post_payroll_journal` (journal, off by default, no screen found); `pb_lp_adopted` (leave).

### 2.3 Settings outside the engine that change who is asked

| Setting | Effect | Where |
|---|---|---|
| `pb.hiring.country.rule.ta_lead_id`, `cover_hr_fallback_id`, away dates | who approves recruiter cover, per country | `pb_hiring/models/cover_routing.py:8-14`; save `pb.hiring.act('country_save', {id, field: 'lead' / 'standin' / 'away', value})`, `facade_f2.py:50, :327` |
| `res.company.pb_mr_approver_id` | who "their manager" is on a hiring request | `pb_hiring/models/journey.py:557` |
| Expense approver on the employee | who "their manager" is on an expense | `pb_me_expense/models/expense_claim.py:256` |
| `approver_user_id` on the extension | who "their manager" is on an extension | `contract_extension_approval.py:66` |

### 2.4 "Their manager" is not safe just because the engine allows it

`manager_mode` is True for every chain type (SHIM:463), even with no employee on the record.
- `orgplan` and `payreview`: no employee, so **every** request would stop at "manager missing".
- `hiring_offer`: "manager's manager" always returns nobody.
- `fnf`, `letters`: the manager is found through the person's own login (ADP:214), so people without a login block. Same for manager's manager on `contract` and `verdict`.
- The coverage check does not scan manager steps (ENG:1112), so **no warning shows any of this**.

## 3. The 65 questions

Every row: area `area_approvals`, shape `path`, **answer_hint empty** (`eval="False"`), one distinct `process_key`. All texts read "Who should sign off on …?".

Verdicts: **A** the engine route can hold the answer; **B** the owning module's own setting; **C** duplicate of another question; **D** nothing to save; **E** a file or a list of people.

| Question | QX line | Asks who signs off on | Request type | Verdict | "Their manager" works | Facts a limit can use | Default route | Note |
|---|---|---|---|---|---|---|---|---|
| AP-01 | 1584 | records from another system | `arrivals` | A | N | rows (no money) | HR lead |  |
| AP-02 | 1597 | equipment requests | `assets` | A | Y | none (category, country, spare_available) | manager → equipment | example promises a money limit; the type has no money fact |
| AP-03 | 1610 | awards | `awards` | A | Y | amount | Head of pay |  |
| AP-04 | 1623 | back pay | `backpay` | A | N | amount | Head of pay |  |
| AP-05 | 1636 | pay bands | `bands` | A | N | max_move_pct | Head of pay |  |
| AP-06 | 1649 | change to bank details | `bankchange` | C→AP-45 | – | – | HR lead → Finance | `pb_bank_ocr/models/pb_bank_self_service.py:88-92`: new requests travel `records_bank` when that row exists; this route only serves old requests |
| AP-07 | 1662 | create bank file | `bankfile` | A | N | control_total | payroll check → Finance |  |
| AP-08 | 1675 | salary and contract changes | `contract` | A | Y (manager2 needs a login) | wage (+ touches_pay) | HR lead → Finance if pay changes | replacing steps drops the pay condition |
| AP-09 | 1688 | attendance corrections | `correction` | A | Y | minutes | slot manager-or-HR, conditional | default uses adapter slots; see 4.5 |
| AP-10 | 1701 | example data on a real account | `demo` | A | N | none known | Country director | low value to a client |
| AP-11 | 1714 | expense claims | `expense` | A | Y = expense approver, else manager (`expense_claim.py:256`) | amount | manager → Finance |  |
| AP-12 | 1727 | contract extension | `extension` | A | Y = approver on the record (`contract_extension_approval.py:66`) | months | manager → lifecycle |  |
| AP-13 | 1740 | government filings | `filing` | A | N | none (country, period) | payroll manager |  |
| AP-14 | 1753 | final pay | `fnf` | A | Y, needs the leaver to have a login | net_amount | HR lead → Finance |  |
| AP-15 | 1766 | fund and tax payments | `fundpay` | A | N | amount | Head of pay |  |
| AP-16 | 1779 | exchange rates and budgets | `fx` | A | N | amount_total | Finance → finance controller |  |
| AP-17 | 1792 | request with no route | `generic` | A | Y | amount | Approver | best fixture for tests |
| AP-18 | 1805 | change a goal | `goal_change` | A | Y | goals, late, changed_before | manager → HR lead |  |
| AP-19 | 1818 | new goal sheet | `goal_set` | A | Y | goals, late | manager → HR lead |  |
| AP-20 | 1831 | recruiter cover | `hiring_cover` | B | own setting | – | "manager" step = talent lead | see 2.3; HI-01 already asks part of it |
| AP-21 | 1844 | job description | `hiring_jd` | C→AP-23 | – | – | none | route retired (`pb_hiring/models/jd.py:13`, `jd_approval.py:28`); never connected |
| AP-22 | 1857 | job offer | `hiring_offer` | A | Y = hiring manager; manager2 always blocks (`offer_approval.py:156`) | annual_total, monthly_total | hiring manager → HR lead |  |
| AP-23 | 1870 | open a new role | `hiring_request` | A (partly B) | Y = company "Manpower request approver" if set, else requester's manager (`journey.py:557`) | budget_cost, headcount, over_budget | HR lead → named approver | `res.company.pb_mr_approver_id` overrides the word "manager" |
| AP-24 | 1883 | announcement | `hr_comm_post` | A | Y = manager of the person responsible | people | HR lead |  |
| AP-25 | 1896 | job changes | `jobchange` | A | Y | new_wage, pay_rise_pct | manager (cond.) → HR lead → Finance (cond.) | changes_pay condition would be dropped |
| AP-26 | 1909 | payroll journal and funding | `journal` | A, but asleep | N | amount | no approval needed | asked only when `pb_post_payroll_journal` is on (`payroll_journal.py:370,392`); I found no screen for that switch. "Funding" has no step at all |
| AP-27 | 1922 | leave | `leave` | A, done | – | – | leave paths | already `LeaveApproval` (PK:1222) |
| AP-28 | 1948 | letters to people | `letters` | A | Y, needs a login | none (has_pay_figures) | HR lead |  |
| AP-29 | 1961 | past pay records | `loads` | A | N | amount_total | payroll check → HR lead |  |
| AP-30 | 1974 | loans and advances | `loan` | A | Y | amount (also kind: loan / advance, `pb_loans/models/loan.py:622-645`) | Head of pay |  |
| AP-31 | 1987 | connected-system rules | `mappings` | A | N | none | payroll manager |  |
| AP-32 | 2000 | employee record changes | `master` | A | Y | none (fields_class) | HR lead |  |
| AP-33 | 2013 | salary certificate | `me_certificate` | A | Y | none | HR lead |  |
| AP-34 | 2026 | own details | `me_details` | A | Y | none (kind) | HR lead |  |
| AP-35 | 2039 | close or reopen a month | `month` | A for reopening, D for closing | N | runs_done_in_month | payroll manager | closing is immediate and never asked (`month_approval.py:8-9,33`) |
| AP-36 | 2052 | new hire and first contract | `newhire` | A | N | wage | HR lead |  |
| AP-37 | 2065 | org chart changes | `orgplan` | A | ! always blocks | people, crosses_teams | HR team | the plan has no employee field (`pb_orgchart_plan.py:45,85`) |
| AP-38 | 2078 | overtime | `overtime` | A | Y | hours | manager |  |
| AP-39 | 2091 | one person's pay | `paychange` | A | Y | new_wage, pct | HR lead → Finance (cond.) → director |  |
| AP-40 | 2104 | pay review | `payreview` | A | ! always blocks | budget, proposed, people | HR lead → Finance (cond.) → director | `employee_field=None` (`pb_pay_approval.py:59`) |
| AP-41 | 2117 | pay run | `payrun` | A | N | net_total, gross_total, variance_pct, payslip_count | payroll check → HR lead review → Finance |  |
| AP-42 | 2130 | send payslips | `payslips` | A | N | slip_count | tell HR lead + no approval |  |
| AP-43 | 2143 | recognition | `recognition` | A | Y (nominee's manager) | award_amount | manager → HR lead |  |
| AP-44 | 2156 | several staff records | `records` | A | N | people | HR lead (area) → Finance if touches_bank |  |
| AP-45 | 2169 | bank details from Records | `records_bank` | A | N | none (people) | Finance ("A second person") | carries every new bank change, so it must also answer AP-06 |
| AP-46 | 2182 | release payments | `release` | A | N | amount | Finance → director | example "two signers must agree": two steps in order (`approval_seed.py:69-94`) or one joint step |
| AP-47 | 2195 | reopen a pay run | `reopen` | C→AP-41 | – | – | – | `pb_payruns/models/approval_seed.py:114` |
| AP-48 | 2208 | resignations | `resign` | A | Y | notice_days | manager → lifecycle | title also says contract extensions; those are AP-12 |
| AP-49 | 2221 | corrections to past pay | `retro` | C→AP-29 | – | – | – | `payroll_import_approval.py:417`. AP-04 (back pay) is the closer real topic |
| AP-50 | 2234 | access and hand-over | `roles` | A | N | none (temporary) | Approver | length of access is not a route setting |
| AP-51 | 2247 | one-run pay entries | `runonly` | A | N | amount_total | payroll manager |  |
| AP-52 | 2260 | pay scale rises | `scaleraise` | A | N | monthly_cost, rise_pct | HR lead → Finance |  |
| AP-53 | 2273 | change a pay scheme | `scheme` | A | N | none (touches_tax) | scheme owner review → payroll manager → director |  |
| AP-54 | 2286 | people to pay schemes | `schememap` | A | N | employees_moved | payroll manager |  |
| AP-55 | 2299 | statutory rates | `statutory` | A | N | rows_changed | payroll manager → director |  |
| AP-56 | 2312 | support access | `support` | A | N | minutes | Approver, independence OFF | the independence_off tick appears on every save |
| AP-57 | 2325 | suspend / close / change plan | `tenant` | D for a client | N | destructive | platform owner ×2 | platform-only: connected only where `pb_tenants` is installed (`tenant_approval.py:240`), and rails hold the row (RAILS:45) |
| AP-58 | 2338 | weekly timesheet | `timesheet` | A | Y | total_hours, ot_hours | manager review → HR lead |  |
| AP-59 | 2351 | training cost claim | `training_claim` | A | Y | amount, but typed `float`: **limit refused** | HR lead | see trap T9 |
| AP-60 | 2364 | more time on a course | `training_delay` | A | Y | days_asked, days_late | manager |  |
| AP-61 | 2377 | course request | `training_request` | A | Y | amount | manager → HR lead (cond.) |  |
| AP-62 | 2390 | business trips | `trip` | A | Y | estimated_total, advance, days, work_abroad | manager → Finance → HR lead |  |
| AP-63 | 2403 | trip advance settlement | `tripadvance` | A | Y | amount | Head of pay |  |
| AP-64 | 2416 | unlock a day | `unlock` | A | N | days, days_in_closed_payroll | payroll manager | overlaps WF-25 |
| AP-65 | 2429 | probation verdicts | `verdict` | A | Y (manager2 needs a login) | tenure_months | manager → lifecycle | "pass" is never asked (`verdict_approval.py:9-13`) |

**Totals: A 59 (AP-27 already done, so 58 to build), B 1, C 4, D 1, E 0.** AP-35 is half D, AP-23 is part B and AP-26 is asleep; each is counted once, under A.

### 3.1 The fewest patterns

| Pattern | Questions | Engine fields | Service |
|---|---|---|---|
| **P1. Route** (one generic pack, set up by `process_key`) | all 58 | steps: kind, who; or the no-approval route | validate ENG:967 → `save_draft` + `publish`; or MX:2046 |
| ↳ P1a with "their manager" | 30 (the "Y" rows; leave, orgplan, payreview excluded) | who `manager` / `skip` | |
| ↳ P1b responsibilities and people only | 28 (26 "N" rows + orgplan + payreview) | who `role` / `people` | |
| **P2. Extra approver above a limit** (an option inside P1) | types with a numeric fact in the table | `condition` on the type's own fact | same save |
| **P3. Who holds each responsibility, and the backup** | AR-03, needed by every P1 answer that names a responsibility | RESP | `set_responsibility` |
| **P4. Cover while away** | AR-04 | DELEG | `set_delegation` |
| **P5. Recruiter cover** | AP-20 | `pb.hiring.country.rule` | `pb.hiring.act('country_save')` |

Options inside P1, not patterns: "both must agree" (`joint`; AP-46), "any one of" (`any`; pools), "tell someone" (`notify`). No AP question asks for time limits or reminders.

Responsibilities on offer: hr_lead (pool), finance, payroll_mgr, director, scheme_owner, budget, signatory (pool), access, equipment, pay_head, lifecycle, finance_controller, approver, reviewer (`pb_approval_config/data/roles*.xml`). Keep `platform_owner` hidden. Choose by key, not by name.

### 3.2 Overlap with other questions (list only)

| Question | Line | Overlaps | Adapter today |
|---|---|---|---|
| **WF-25** correct a clock reading / unlock a day | QX:793 | AP-09, AP-64 | none |
| WF-12 overtime limits; WF-13…WF-17 | QX:610-683 | not approval (limits); AP-38 holds who approves | Ceilings and others |
| AT-05 may pay start with missing approvals | QX:1126 | none (a pay-run rule) | Section |
| AR-01 who approves each request | QX:1237 | **all of AP** | none |
| AR-02 steps above an amount | QX:1248 | P2 | none |
| AR-03, AR-04 holders, cover | QX:1263, :1277 | P3, P4 | `ApprovalPeople` SA:603 (refuses pool responsibilities, so HR lead cannot be set) |
| AR-05 route per scheme / division | QX:1292 | per-place bindings | none |
| AR-06 skip, several people, someone else | QX:1305 | joint / any / safeguards | none |
| EX-08 trips, advances, claims | QM:840 | AP-11, 62, 63 | none |
| HI-13 over budget | QM:1017 | AP-22, 23 | none |
| HI-19 request for a new role | QM:1097 | AP-23 | none |
| HI-01 who looks after hiring and covers | QM | AP-20 | `HiringPeople` SA:758 |
| IN-07 routine changes from the staff sheet | QM:1695 | AP-32, 44 | none |
| WS-13 support access | QX:142 | AP-56 | none |
| LV-14 | QX:1936 | retired into AP-27 | – |

Of WF-01 … WF-30, **only WF-25 is an approval question**.

## 4. Saving safely, per pattern

### 4.1 P1 and P2: route

- **Snapshot:** full `definition` JSON, published version id, binding id and revision, workflow id. The simple payload is not enough: it cannot rebuild conditions, tiers, tell steps, titles or safeguards.
- **Undo:** publish a **new** version holding the old definition. Refuse if the binding, its revision or the published version has changed. The old definition raises its own warnings, so undo needs ticks too (precedent `test_packs.py:1049`). Undo of "no approval" = `undo_no_approval_bulk` with the stored note.
- **Side effects:** none on finished requests. Requests in flight keep the old steps for good. Say how many (`publication_preview`, or the count at MX:2030).
- **Keep:** safeguards from the current version (already done, SA:570). Independence stays as it is.

### 4.2 When to refuse, or show fixed

| Situation | Do |
|---|---|
| Not connected, or covered by another row | do not ask; show "Decided with <other request>" (MX:347, :371) |
| Unfinished draft in the Matrix | refuse and link to that route |
| Route used by more than one binding, or `managed_by` set | refuse and link |
| Parts of the business have their own route | save the company route; say the exceptions stay (`_matrix_row` counts them) |
| Current route has a condition, tier, tell, joint, any or slot step the pack cannot show | show it in words (`D.sentence`, DEF:197); warn it will be replaced; keep undo |
| A responsibility nobody holds | allow the answer, block the save, point to AR-03 |
| "Their manager" where 2.4 says it blocks | do not offer it |
| Binding paused, pinned or dated | refuse (as `_binding` SA:563 does today) |

### 4.3 P3 and P4: holders and cover

- Snapshot the holder, backup, pool, scope and dates. Undo writes the old holder back; if nobody held it, `clear_responsibility`.
- **Side effect:** waiting requests can move to the new people at once. Needs a tick.
- Holders cannot overlap (RESP:120). Pools have no backup. Cover cannot be deleted; undo = `end_delegation`.

### 4.4 P5: recruiter cover

- `country_save` returns the earlier value as `before`; use it as the snapshot. Refuse if there is no active country row. People must be internal users of the company (`cover_routing.py:13`).
- No publish and no warnings. If nobody is set for a country, sending a cover request is refused.

### 4.5 Special default routes

`correction` uses adapter slots and conditions; `payslips` = tell + no approval; `jobchange`, `contract`, `paychange`, `payreview` and `training_request` carry conditions. P1 would flatten all of these. Show "Keep what is set now" as the first choice.

### 4.6 "Asked later"

| Depends on | Affects |
|---|---|
| Area switched off (`applies_to_id`) | already filtered (`plan.py:56`) |
| Module not installed, so not connected | should be hidden; **not** done today |
| Staff logins and managers loaded | routes with a named person or "their manager" |
| AR-03 holders | every route naming a responsibility |
| At least one pay scheme | nothing in the engine requires it; only per-scheme exceptions |

### 4.7 Ticks to show

1. Each engine warning, in its own words. `Pack.confirmation` must return exactly `checks['warnings']`; the review matches codes exactly (RV:562-569).
2. "N requests already waiting keep the old steps."
3. "This replaces steps that only apply sometimes", when conditions, tiers or tell steps are lost.
4. "No approval needed" on a money type (`money_fast`, MX:2066). Money rows: awards, backpay, bankfile, expense, fundpay, hiring_offer, hiring_request, jobchange, journal, loan, payreview, records_bank, release, scaleraise, tripadvance. **paychange, payrun, payslips and fnf are not marked money**, so the engine gives no extra warning there.
5. Rows with ticks are left out of "save all" (RV:514-516). With one approver almost every row has a tick, so **bulk save will skip most of stage 3**.

## 5. How the leave approval pack works

`LeaveApproval` PK:1222. Payload `{steps: [{kind}], scope, long_days}`; kinds manager, manager2, head, hr, payroll. Two branches: leave paths (adopted) and the ordinary company route (not adopted).

| Part | Reuse for other types? |
|---|---|
| Company-route branch: `_route`, `_legacy_blocked`, `save_access`, `can_open`, `review_link` | **yes**, almost as it is; these read `question.process_key` through `Approval` |
| `confirmation` → `Approval.publication_checks` (SA:576) → warnings as ticks | **yes** |
| `_save` → `Approval._save(…, confirmations=…)`; `target_ids` / `same_target` = [workflow, published version] | **yes** |
| `from_answer`, which converts old `rows` | **yes, extended**; today it rejects names and amounts |
| `_route_steps` | **no**. Reads only manager steps, returns None for anything else, so there is no undo. Replace with a full-definition snapshot. |
| `Approval._who` for roles | **no**. Matches by name; needs keys. |
| `choices` (from `leave_path.STEP_KINDS`), `example` (`pb.leave.setup.try_example`), `_shared_change`, scope, adoption tick, long days, long-path `warnings` SQL | leave only |

Also needed: `cases.py:_cases_approvals` and `past.py` read `requirement.records` as a `[workflow, version]` pair (so keep that shape for P1), and they only try different values of the fact `amount`. Examples for limits on other facts would be wrong.

## 6. Tests

| Area | File | Reuse |
|---|---|---|
| Old adapter | `test_review.py:64` (steps from a payload), `:75` (saves AP-17, walks two amounts through the inbox) | `make_user`; `self.answer`, `self.change` |
| Copy leave steps | `test_answers.py:212` | locks in the `head` → role-name result |
| Pack cycle | `test_packs.py:32` `TestQuestionPacks`: `pack()`, `confirm()`, `change()`, `round_trip()` | **`round_trip` is the pattern for P1** |
| Ticks on save and undo | `test_packs.py:1049` | the exact recipe for warnings |
| Publish permission | `test_packs.py:1177` | |
| Workbook path sheet | `test_workbook.py:130` | columns kind, name, amount, currency |
| Engine | `biz_approval_workflow/tests/common.py` `ApprovalCase` (`hold`, `workflow`, `publish`, `bind`, `ask`, `decide`, `_clear_seeded`); step builders at the top | |
| Publish rules | `test_publish.py:26` (warnings), `:48` (unsaved definition), `:77` (in flight), `:106` (gaps) | |
| Matrix services | `pb_approval_config/tests/common.py` `MatrixCase`; `test_matrix_facade.py`; `test_bulk_no_approval.py:28` (exact undo) | |

Notes: `generic` (AP-17) is always connected and is the safest type for fixtures. A new test company is seeded with routes and holders, so `ApprovalCase` clears them; use `with_context(pb_lp_keep_legacy=True)` when a company must stay on its own leave route. **No test covers an old-adapter save with one approver**, which is why 0.2 row 1 went unnoticed.

## 7. Traps

| # | Trap |
|---|---|
| T1 | 64 questions look answerable today and most answers fail at save (0.2). |
| T2 | **All 65 hints are empty**, so the client sees no list of what to give. |
| T3 | Opening a route in the Matrix creates a draft, which blocks our save. A review link that opens the route causes the refusal it links to. Link to the list, or discard an unchanged draft. |
| T4 | Label "Settings › Approvals", screen title "Approval Matrix". |
| T5 | Examples that promise what the type cannot do: AP-02 (money limit on equipment), AP-35 (approve closing), AP-26 (confirm funding), AP-37 (both department heads; no such step outside leave), AP-50 and AP-56 (how long access lasts), AP-57 (a different decider for each action), AP-45 (a check per row). |
| T6 | One type, two decisions: a route per *kind* exists in the model (`kind_key`) but no screen or service can create one (MX:2349). So AP-57's "separate decision makers" cannot be saved. |
| T7 | AP-48's title mentions contract extensions; those follow AP-12. The catalogue name is wrong too (`processes.xml`, `resign`). |
| T8 | Examples for bank file, pay run, final pay and similar name a "payroll officer" or "Treasury". No Treasury responsibility exists; the nearest is Finance approver or Bank signatory. |
| T9 | AP-59 training claims: the fact `amount` is typed `float`, which the engine does not count as a number, so any limit is refused (`pb_training/models/claim_approval.py`). One-word product fix. |
| T10 | Review rows use the catalogue name, not the question ("Retro adjustments and carry-overs", "Role grants and access hand-overs"). |
| T11 | Errors containing "_" or "odoo" become a vague sentence (RV:643). Pack messages must avoid both. |
| T12 | `remote_work` is connected and has no AP question. |
| T13 | Document reading gives no field spec for path questions (`reading.py:_target_info`), and accepting a reading **adds** steps to the end (`reading.py`, around :585). |
| T14 | **Scope of a responsibility.** The old adapter always writes scope `company` (SA:540). `hr_lead` does not fall back to the whole company, so where HR leads are named per part of the business only, a `company` step finds nobody. Pay-data files need the opposite: scope `area` can never match, because they belong to a pay scheme (`payroll_import_approval.py:346-353`). P1 must take the scope from the type's current default route, not one fixed value. |

**"Odoo" in user-visible strings:** none found by search in `pb_client_setup`, `biz_approval_workflow`, `pb_approval_config`, `pb_leave_setup` (py, xml, js, po). **Customer names on shared screens:** none found; matches are code comments only.

## 8. Recommended build

| Task | Content | Why |
|---|---|---|
| **1. Stop asking what cannot be saved** | Filter on connected, not just present. Retire AP-06 → AP-45, AP-21 → AP-23, AP-47 → AP-41, AP-49 → AP-29 (`retired_into`, as LV-14 did). Hide AP-57 from clients. | Small; removes 5 dead questions |
| **2. People first: P3 + P4** (AR-03, AR-04) | Include pool responsibilities | Without holders every route warns or blocks |
| **3. Route pack: P1** | One class; choices per type from the engine, corrected by 2.4; full-definition snapshot; ticks; no-approval choice | Covers 58 questions with one build |
| **4. Limits: P2** | Per-type fact and unit; plain "more than" | Touches examples in `cases.py` / `past.py`, so keep it separate |
| **5. Client page** | One table for all request types instead of 58 pages; replace "same as Time off" with a copy that respects each type | The number of pages is the real burden |
| **6. AP-20 and wording** | P5; fix T5, T7, T8 examples; fill hints | Independent |

Risk order: 3 is the large one; 1 and 2 make it testable. Leave AR-01, AR-02, AR-05 and AR-06 until 3 and 4 are done, then retire what they duplicate.

### Questions for the owner

1. **One page or many?** Should a client see one table of all requests, with a ready-made choice on each line, or answer 58 separate questions? (Recommended: one table.)
2. **One approver.** When a client says "only the manager approves", should we save it after the administrator ticks "only one person signs this off", or ask the client for a second person on anything that pays money? (Recommended: tick; ask for a second person only on money.)
3. **No approval needed.** May a client choose this for themselves, including for payments, or only an administrator? (Recommended: client may ask; money needs an administrator's tick.)
4. **Limits.** At exactly 500, does the extra approver step in? Today "above" means more than 500. (Recommended: keep "more than" and say so on screen.)
5. **Requests already waiting.** They finish on the old steps. Is a line saying how many enough? (Recommended: yes.)
6. **Closing a pay month.** Nobody is asked today; only reopening is approved. Drop "closing" from the question, or build an approval for it? (Recommended: drop it.)
7. **Payroll journal.** The approval never runs unless a switch is on, and I found no screen for that switch. Hide the question or add the switch? (Recommended: hide until there is a switch.)
8. **Questions for us, not clients.** Hide "suspend a workspace" and "example data" from clients? (Recommended: yes for both.)
9. **Remote work** has an approval but no question. Add one? (Recommended: yes, same pack.)

## 9. NOT VERIFIED

- Nothing was run. The claim that single-approver answers fail comes from reading RV:627, SA:582 and ENG:1184 together, not from a failing test.
- Facts per type came from a script that reads the code, checked by hand for loan, trip, month, generic and verdict. "none" in the table means none found.
- Default routes in the table: `payrun`, `loads`, `runonly`, `records`, `records_bank`, `scheme` and the four in `pb_pay_delivery` were read in full; the others come from the seed calls.
- Whether `hiring_jd` is marked covered on a **fresh** database: only a migration sets it.
- Which clients have `pb_tenants` and the other owning modules installed; no database was read.
- That `pb_post_payroll_journal` has no screen: searched py, xml and js for the field name only.
- `publication_preview` and `engine.preview` were read, not exercised, with an unsaved definition.
- Line numbers inside PK for `_save`, `target_ids` and `from_answer` were not rechecked, so they are named without lines. The other line numbers were read in this checkout and may shift.
