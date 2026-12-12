# OPENROLE — verified plumbing facts (do not re-derive)

Read-only study, 2026-12-12. Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole`, branch `openrole`,
HEAD `a52631b55` (cut from origin/19.1). Every `path:line` is from THIS worktree. Paths without a module prefix are
relative to `pb_hiring/`. "NOT VERIFIED" = could not be proven by reading; nothing here was executed.

Module versions now: `pb_hiring` **19.0.2.31.11** (`pb_hiring/__manifest__.py:184`), `pb_guided_studio` 19.0.1.9.3,
`pb_leave_setup` 19.0.1.3.5, `pb_new_hire` 19.0.1.10.4, `pb_hiring_internal` 19.0.1.2.0.

**White-label rule (binding on every handover and every build phase):** the word "Odoo" must never appear in any
user-visible string (labels, `_t()`, `_()`, template text, action/menu names, field `string=`/`help=`, selection labels,
manifest name/summary, mail templates, `.po` msgstr). Use "Payobook" or a neutral term. Technical identifiers
(`from odoo import`, xml ids, addon names, comments, docs) are not touched.

Index: §1 role model · §2 quick dialog · §3 stages · §4 interviews · §5 advert · §6 application form · §7 publishing ·
§8 after the offer · §9 budget and sign-off · §10 who recruits · §11 security · §12 guided shell · §13 retiring
surfaces · §14 entry points · §15 tests/conventions/ledgers · §16 surprises.

---

## 1. The role model — `pb.hiring.requisition`

One model = the role AND its hiring request (RC-D6). `_description = 'Hiring request'`, `_inherit = ['mail.thread',
'mail.activity.mixin', 'biz.approval.chain.mixin']`, `_order = 'id desc'` (`models/requisition.py:86-91`).

### 1.0 Where the model is extended (all files)

| File:line | Adds |
|---|---|
| `models/requisition.py:86` | base model, `pb.hiring.step` (`:42`) |
| `models/requisition_approval.py:37-49,67` | `register_chain(...)`, route facts |
| `models/requisition_a3.py:29` | agencies, offers, checks, filled counts |
| `models/journey.py:548` | `pb_target_close_date`, `pb_role_level`, assignment/JD files |
| `models/board_p1.py:150` | `pb_visible_stage_ids` + create fill |
| `models/forms_p2.py:799` | `pb_form_id` + create copy |
| `models/requests_p3.py:287` | request facet, ask/remind, budget confirmed, confidential, advert template |
| `models/privacy_p4.py:301` | share defaults |
| `models/scorecards_p5.py:270` | `scorecard_family` |
| `models/agency_p7.py:361` | agency portal computes, submissions |
| `models/hooks_p8.py:248` | `_request_write` fires `request_sent_in` / `request_agreed` events |
| `models/signoff_advisory.py:435` | `_offer_block_reason` advisory override |
| `models/rules_rfit.py:53` | `opened_on` stamping on create/write |
| `models/countries_f2.py:179` | country rule lookups, stage set, signer, tz, budget people |
| `pb_hiring_internal/models/requisition.py:71` | `pb_staff_posting` (who can apply) |
| `pb_plan_hiring/models/plan_hiring.py:33` | `pb_plan_id`, `pb_plan_line_key` + UNIQUE constraint |
| `pb_org_structure/models/hiring_pause.py:29` | create refused when hiring is paused; send-in refused when paused |

Import order (decides override order): `models/__init__.py:2-86` — base block (`requisition`, `requisition_approval`, …,
`requisition_a3`, …) then `journey`, `board_p1`, `forms_p2`, `requests_p3`, `facade_p3`, `privacy_p4`, …,
`scorecards_p5`, …, `agency_p7`, …, `hooks_p8`, …, `signoff_advisory`, `rules_rfit`, `countries_f2`, …

### 1.1 Fields set-up touches, grouped

Legend: Req = required; RO = readonly; C = computed; S = stored; `copy=False` noted as nc.

**Identity**

| Field | Type / label | Req | Default | Notes | Line |
|---|---|---|---|---|---|
| `name` | Char "Reference" | | `_('New')` | RO, nc; from `ir.sequence` code `pb.hiring.requisition` in create (`data/ir_sequence.xml:9-11`) | `requisition.py:118-119`, `:252-256` |
| `title` | Char "What the role is called" | **yes** | — | tracking; `_act_new_role` trims to 120 | `:120-123` |
| `role_type` | Selection `ROLE_TYPES` "Why it is needed" | **yes** | `new_role` | values new_role / growth / replacement / sensitive_replacement (`hiring_common.py:149-154`); `SENSITIVE_TYPES=('sensitive_replacement',)` `:158` | `:124-129` |
| `department_id` | M2o hr.department "Which part of the business" | **yes** | — | onchange fills `reporting_manager_id` from dept manager (`:298-303`, form only) | `:130-132` |
| `company_id` | M2o res.company | **yes** | `env.company` | `_act_new_role` sets it to the dept's company | `:133-135` |
| `country_id` | M2o res.country "Country" | no | — | drives country rule, stage set, channels, letter, signer; required by the send-in checklist (`requests_p3.py:719-720`) | `:136` |
| `location` | Char "Where they would work" | | | send-in checklist key `city` | `:137` |
| `pb_role_level` | Char "Role level / seniority" | | | optional in checklist | `journey.py:550` |
| `scorecard_family` | Selection `ROLE_FAMILIES` "Kind of role" | | from matched preset on create | tech / non_tech / operations / gtm / other (`hiring_common.py:326-335`) | `scorecards_p5.py:272-275`, fill `:277-286` |
| `is_confidential` | Boolean "Confidential" | | False | nc; write `True` → `_apply_confidential` (`requests_p3.py:402-405`, `:515-530`) | `requests_p3.py:347-351` |
| `pb_staff_posting` | Selection outside/both/staff "Who can apply" | **yes** | `outside` | nc; `staff` takes the job off the careers page (`pb_hiring_internal/models/requisition.py:152-170`) | `pb_hiring_internal/models/requisition.py:26-30,73-79` |

**Numbers / dates**

| Field | Type / label | Req | Default | Notes | Line |
|---|---|---|---|---|---|
| `headcount` | Integer "How many people" | **yes** | 1 | constraint ≥1 (`:291-296`); facades clamp 1..500 | `requisition.py:138-139` |
| `target_start_date` | Date "Wanted by" | | | `date_field` of the approval chain (`requisition_approval.py:47`); set by plan-made requests (`pb_plan_hiring/models/plan_hiring.py:243`) | `requisition.py:140` |
| `pb_target_close_date` | Date "Target position closing date" | | | send-in checklist key `close_by` (`requests_p3.py:735-736`); in chain revision stamp (`journey.py:562-569`) | `journey.py:549` |
| `opened_on` / `closed_on` / `filled_on` | Date | | | RO nc; system-written | `requisition.py:227-228`, `requisition_a3.py:64` |
| `closing_note` | Text "Why it was closed" | | | nc; written by `action_close(note)` | `requisition.py:229` |
| `days_open` | Integer C | | | | `:238`, `:281-289` |

**Budget / cost** (full logic in §9)

| Field | Type / label | Notes | Line |
|---|---|---|---|
| `currency_id` | M2o "Currency", **required**, default company currency | | `requisition.py:165-167` |
| `budget_cost` | Monetary "What it is expected to cost" | tracking; annual; checklist key `budget` (>0) | `:168-172` |
| `budget_confirmed` | Monetary "Confirmed budget" | nc, tracking | `requests_p3.py:334-338` |
| `budget_agreement` | Selection not_yet/agreed/declined "Budget" | default `not_yet`, nc; "blocks nothing" | `requests_p3.py:339-342`; values `hiring_common.py:193-197` |
| `budget_status` | Selection unknown/within/over | RO nc; written by `_refresh_budget` | `requisition.py:173-175`; values `hiring_common.py:206-210` |
| `budget_remaining`, `budget_currency_id`, `budget_over_by`, `budget_checked_on`, `budget_note` | RO nc, system-written | | `requisition.py:176-187` |
| `budget_flag_sig`, `budget_flagged_on` | RO nc | once-per-figures guard for the over-budget mail | `requests_p3.py:343-345` |

**People / team**

| Field | Type / label | Notes | Line |
|---|---|---|---|
| `requested_by_id` | M2o hr.employee "Asked for by" | `ondelete=restrict`; `_act_new_role` sets the creator's employee (`facade_p3.py:297-300`); `employee_field` of the chain | `requisition.py:144-146` |
| `requested_by_user_id` | M2o res.users, C S RO | used by record rule `rule_requisition_own` | `:147-149`, `:267-272` |
| `reporting_manager_id` | M2o hr.employee "Who they would report to" | checklist key `reports_to` | `:150-151` |
| `recruiter_id` | M2o res.users "Recruiter" (internal) | filled from country rule on create if empty (§10) | `:152-154` |
| `recruiter_manager_id` | M2o res.users "Recruiter's manager" | legacy; filled from rule | `:155-157` |
| `asked_employee_id` / `asked_user_id` / `asked_by_id` / `asked_on` / `ask_message` / `remind_every_days` (default 2) / `last_reminded_on` / `remind_count` / `escalated_on` | request "Ask a manager" state | all nc except `remind_every_days` | `requests_p3.py:293-308` |
| `agency_vendor_ids` | M2m pb.vendor (recruitment) "Agencies helping with this" | write → notice per added agency (`requisition_a3.py:177-201`) | `requisition_a3.py:36-41` |
| `agency_vendor_id` | C/inverse over the m2m (legacy) | | `:42-46` |
| `cover_id` | C, non-stored | who stands in for the recruiter today | `:57-58`, `:91-103` |
| `default_share_parts` / `default_share_with` | what the hiring manager sees of each new candidate | default `DEFAULT_PARTS` / `hiring_manager` | `privacy_p4.py:303-308` |

**Stages / rounds** (§3)

| Field | Notes | Line |
|---|---|---|
| `pb_visible_stage_ids` | M2m hr.recruitment.stage "Columns this role shows"; filled on create from preset | `board_p1.py:152-157`, fill `:159-166` |
| `step_ids` | O2m `pb.hiring.step` "Stages", `copy=True` | `requisition.py:199-200` |
| `pb_assignment` / `pb_assignment_file` / `pb_assignment_filename` | "Include an assignment" + brief file | `journey.py:551,554-555` |

**Advert / JD** (§5)

| Field | Notes | Line |
|---|---|---|
| `requirements` | Text "What the person needs to be able to do"; copied to `hr.job.requirements` by `_ensure_job` | `requisition.py:159-161`, `:751-752` |
| `remarks` | Text "Anything else worth saying" | `:162` |
| `jd_ids` | O2m pb.hiring.jd | `:195-196` |
| `jd_current_id` | M2o "The advert in use", nc — **system-filled only** by `pb.hiring.jd._become_current` (`jd.py:177-180`) | `:197-198` |
| `jd_template_id` | M2o pb.hiring.jd.template "Advert template" | `requests_p3.py:352-354` |
| `advert_stale` | Boolean nc | `requests_p3.py:355-356` |
| `pb_jd_file` / `pb_jd_filename` | attachment; satisfies checklist key `needs` instead of `requirements` | `journey.py:552-553`; `requests_p3.py:730-732` |

**Form** — `pb_form_id` M2o pb.hiring.form "Application form", nc; role's own copy made on create (`forms_p2.py:801-826`).

**Publishing** (§7)

| Field | Notes | Line |
|---|---|---|
| `job_id` | M2o hr.job "The job", nc — **system-filled** by `_ensure_job` at open/publish | `requisition.py:193-194`, `:702-754` |
| `published` | Boolean "Advertised", RO nc — system-written by `posting.publish_for` | `:226` |
| `posting_ids` | O2m pb.hiring.posting "Adverts" | `:201-202` |
| `referral_open` | Boolean nc "Open to referrals" — auto by `_open_referrals` (RF-D6) | `:218-221`, `:873-890` |
| `referral_announced_on` | RO nc | `:224-225` |
| `referral_ids` | O2m | `:203-204` |

**Offer / joining** — `selected_applicant_id` (set by last-round debrief only, `requisition.py:212-216`), `offer_ids`,
`bgv_ids` (`requisition_a3.py:47-50`), `filled_count` / `offer_out_count` (C S, `:59-75`), `applicant_ids`,
`interview_ids` (`requisition.py:205-208`). Nothing about letter/checks/joining is stored on the role (§8).

**Request / sign-off** (§9)

| Field | Notes | Line |
|---|---|---|
| `state` | Selection setup/open/filled/closed "The role", default `setup`, Req, nc. Chain-guarded: create pops it unless superuser/admin; write refused without the chain token (`biz_approval_chain/models/biz_approval_mixin.py:101-123`). Change ONLY via `_chain_state_write` | `requisition.py:190-192`; values `hiring_common.py:163-168` |
| `request_state` | Selection none/asked/writing/sent_in/hr_ok/agreed/not_approved "The request", default `none`, Req, nc. **Write refused unless `env.su`** (`requests_p3.py:392-395`); change ONLY via `_request_write` (`:408-411`) | `requests_p3.py:290-292`; values `hiring_common.py:177-185` |
| `request_token` | Char, `groups='base.group_system'` — manager page `/hiring/r/<token>` | `requests_p3.py:309-310` |
| `request_saved_on`, `manager_agreed_on`, `manager_agreed_by_id`, `sent_in_by_id`, `handed_on`, `pb_told`, `agreed_on`, `not_approved_reason` | request trail; all nc | `requests_p3.py:311-332` |
| `request_is_agreed` | C | `:358`, `:369-372` |
| `pb_request_url` | C compute_sudo | `:361-367` |
| `pb_plan_id` / `pb_plan_line_key` | **readonly=True** at field level (`pb_plan_hiring/models/plan_hiring.py:36-41`) — set only by `pb_make_hiring_requests` | |

**Counters** — `referral_count`, `applicant_count`, `jd_count` (C, `requisition.py:232-237`).

### 1.2 Constraints

- `_check_headcount`: headcount ≥ 1 (`requisition.py:291-296`).
- `pb_plan_hiring`: `UNIQUE(pb_plan_id, pb_plan_line_key)` (`pb_plan_hiring/models/plan_hiring.py:43-45`).
- No constraint on title/department uniqueness. `hr.job` has a unique (name, company, department) — `_ensure_job` links to an existing job instead of creating (`requisition.py:702-742`).

### 1.3 `create` — every override, and what fires (in effective order)

Outermost first (later-imported / dependent modules wrap earlier ones):

| # | Where | Before `super()` | After `super()` |
|---|---|---|---|
| 1 | `pb_org_structure/models/hiring_pause.py:46-61` | **UserError if the job or the team is paused** | — |
| 2 | `models/rules_rfit.py:61-65` | — | stamp `opened_on` if created with `state='open'` |
| 3 | `models/scorecards_p5.py:277-286` | — | `scorecard_family` from `stage.preset._match(company, dept, country)` (NOT the country Stage set) |
| 4 | `models/requests_p3.py:377-386` | — | if no `recruiter_id`: `_assign_recruiter(tell=True)` → `_apply_country_rule()` → **emails/to-do the recruiter + lead at creation** via `_notify_recruiters` unless the recruiter is the creator (`:421-432`; once-per-role via `pb_told`) |
| 5 | `models/forms_p2.py:806-813` | — | `_pb_ensure_form()` clones the company default form template (in a savepoint `leg`) |
| 6 | `models/board_p1.py:159-166` | — | if `pb_visible_stage_ids` not passed: `(6,0,_pb_default_stage_ids())` |
| 7 | base `models/requisition.py:243-260` | **`_require_raise()` unless superuser** (hiring group or dept head); name from sequence | `_refresh_budget(silent=True)` |
| — | chain mixin `biz_approval_chain/.../biz_approval_mixin.py:111-116` | pops `state` from vals unless allowed | — |

Seams for a studio: pass `pb_visible_stage_ids` (skips preset), `recruiter_id` (skips country-rule assignment and its
notice), `scorecard_family` in create vals. There is **no draft flag**: a created role is immediately a live
`state='setup'` row on the board, home cards and counts.

### 1.4 `write` overrides

| Where | Behaviour |
|---|---|
| `models/requisition.py:453-460` | after write: `_refresh_budget(silent=True)` if `budget_cost/department_id/company_id/currency_id` changed |
| `models/requisition_a3.py:177-201` | `agency_vendor_ids` diff → notice per added/removed agency (each in `_leg`) |
| `models/requests_p3.py:388-406` | **refuse `request_state` unless su**; after: `_flag_budget` if money changed and request is sent; `_apply_confidential` when `is_confidential` set True |
| `models/rules_rfit.py:67-71` | `state == 'open'` → stamp `opened_on` |
| `pb_hiring_internal/models/requisition.py:152-157` | `pb_staff_posting == 'staff'` → off careers page |
| chain mixin `biz_approval_mixin.py:118-123` | `state` refused without the chain token |

`referral_open` written straight by `write` has **no RF-D6 check** (only the facade `_act_toggle_referrals` checks,
`pb_hiring.py:688-700`).

### 1.5 Lifecycle methods (model)

| Method | Signature | Access check | Side effects | Line |
|---|---|---|---|---|
| `_can_raise(user=None)` / `_require_raise()` | | hiring group OR manager of a department in current companies | AccessError sentence | `requisition.py:465-500` |
| `_may_send_in(user=None)` | | hiring group, requester, asked user, dept head | | `:512-526` |
| `action_submit()` → `_request_send_in(by_employee=None)` | | `_may_send_in` unless su; **checklist must be complete** | stamps trail; `_refresh_budget`; route submit (`action_approval_submit`) or `_request_write('sent_in')`; `_hand_to_country_team` (to-dos/mails, once per send-in); `_flag_budget`; timeline note. pb_org_structure refuses when paused | `requisition.py:531-536`; `requests_p3.py:852-895`; `hiring_pause.py:63-65` |
| `action_manager_agree()` | alias of submit | | | `requisition.py:538-541` |
| `action_hr_agree(note)` → `_request_agree(note)` | | route seat decides, else `GROUP_MANAGER` | `request_state` → agreed (via route or `_request_write`) → `_on_request_agreed` (stamp, note, mail recruiter) | `requisition.py:543-546`; `requests_p3.py:1017-1032,1081-1090` |
| `action_refuse(note)` → `_request_decline(note)` | | same | not_approved + recruiter to-do; forgets lead "told" | `requests_p3.py:1034-1049,1092-1103` |
| `action_open_role()` → `_open_for_candidates()` | | **none on the model** (facade `_act_open_role` checks `_require_recruit`, `pb_hiring.py:663-670`) | only from `setup`: `_chain_state_write('open')` → `_on_opened()`: `opened_on`; legs `_apply_country_rule`, `_ensure_job`, `_notify_recruiters`, `_open_referrals` (each savepoint) | `requisition.py:548-552`; `requests_p3.py:437-451`; `requisition.py:678-700` |
| `action_publish()` → `pb.hiring.posting.publish_for(id)` | | facade `_act_publish` → `_require_recruit` | opens a `setup` role first, ensures advert + job, careers page on, postings per platform (§7) | `requisition.py:895-897` |
| `action_mark_filled()` | | none on model; facade `_act_mark_filled` → `_require_write` | state filled, closed_on, referrals off, careers off | `requisition.py:559-570`; `pb_hiring.py:680-686` |
| `action_close(note)` | | none on model; facade `_act_close` → `_require_write` | state closed, withdraws open request, closing_note, careers off | `requisition.py:572-583`; `pb_hiring.py:672-678` |
| `action_reopen()` | | none on model | closed/filled → setup | `requisition.py:585-598` |
| `action_refresh_budget()` | | | notification action | `:438-451` |
| `_ask(employee, message='', every=2)` | | facade `_act_ask_manager` → `_require_recruit` | token, request_state → asked, mail `mail_template_request_ask`, to-do, note; returns `{mailed, who, link}` | `requests_p3.py:563-613` |
| `_remind(manual)` / `_escalate()` | | | 1-hour guard; talent leads told after N working days (`pb_hiring.ask_escalate_days`=3) | `:615-665` |
| `_page_save(values)` | manager page autosave, whitelist | | asked → writing | `:751-819` |
| `_save_focus(focus)` | `{focus_1..3}` → steps "Discussion N" | | creates/updates `pb.hiring.step` | `:821-838` |
| `_request_checklist()` / `_missing_for_send_in()` | `[(key, answered, words)]` | | THE list send-in validates | `:698-749` |
| `_apply_country_rule()` | | | writes `recruiter_id` / `recruiter_manager_id` only when empty | `requisition.py:767-791` |
| `_ensure_job()` | | | find/create `hr.job` by (title, company, dept); syncs no_of_recruitment (sum of open requests on that job), user_id, manager_id, website_description, requirements | `:702-765` |
| `_notify_recruiters()` | | switch `pb_hiring.notify_mail` | mails recruiter / recruiter's manager / rule lead, once each (`pb_told`); "Start hiring" to-do once | `:793-853` |
| `_open_referrals()` | | switch `pb_hiring.referral_auto` | on when open AND final JD AND not confidential/sensitive | `:873-890` |
| `_offer_block_reason()` | | | §9 | `requests_p3.py:1296-1319`; advisory `signoff_advisory.py:438-441` |
| `_request_facts()` | | | `{request_state, request_label, request_tone, asked_name, reminded_ago, remind_every, budget_flag, is_confidential, offer_block_reason, can_send_offer, advert_stale}` (+ `offer_signoff_note` when advisory) | `requests_p3.py:1363-1382`; `signoff_advisory.py:453-457` |

Every paperwork leg runs in `_leg(name, fn)` = `cr.savepoint()` + warning log, never raises (R104,
`requisition.py:652-676`).

### 1.6 Facade verbs that create or open a role (`pb.hiring.act(verb, payload)`)

Dispatcher `pb.hiring.act` → `_act_<verb>` (`models/pb_hiring.py:603-616`); `_get(payload)` browses
`requisition_id|id` as the user, `ensure_one` (`:923-927`).

| Verb | Gate | Creates/does | Line |
|---|---|---|---|
| `new_role` | `_can_recruit()` (cover-only users pass this display gate, then `create` → `_require_raise` decides) | title, dept, company=dept's, headcount, country?, recruiter?, requested_by=me; plain `create` as the user | `facade_p3.py:279-306` |
| `create` (raise wizard) | `_require_raise()` | role + `_request_write('writing')`; journey override adds level, reports-to, files, 3 discussion steps | `pb_hiring.py:618-646`; `journey.py:718-749` |
| `ask_manager` | `_require_recruit` | with no `requisition_id` it **calls `_act_new_role`** then `_ask` | `facade_p3.py:308-330` |
| `open_role` | `_require_recruit(req)` | `_open_for_candidates` | `pb_hiring.py:663-670` |
| `submit` / `send_in` | model `_may_send_in` | `_request_send_in` | `pb_hiring.py:648-655`; `facade_p3.py:349-351` |
| `request_agree` / `request_decline` | model | | `facade_p3.py:353-367` |
| `set_budget` | `_can_recruit(req) or _can_write()` | confirmed + agreement | `facade_p3.py:369-388` |
| `set_confidential` | `_require_recruit(req)` | | `facade_p3.py:390-403` |
| `publish` | `_require_recruit(req)` | `action_publish` | `pb_hiring.py:702-705` |
| `close` / `mark_filled` | `_require_write` | | `pb_hiring.py:672-686` |
| `toggle_referrals` | `_require_recruit(req)` + RF-D6 refusal | | `pb_hiring.py:688-700` |
| `open_requisition` | — | act_window to the native form | `pb_hiring.py:751-756` |
| `pb.decision.plan.pb_make_hiring_requests(plan_id, picks)` | `_require_raise` | one role per plan line, `request_state='writing'` | `pb_plan_hiring/models/plan_hiring.py:199-254` |

---

## 2. The quick "Open a role" dialog, end to end

| Piece | Fact | Line |
|---|---|---|
| Open button | header "Open a role" (`data-coach="hi-raise"`, when `canRecruit`); empty state "Open the first role" | `static/src/xml/hiring_board.xml:85-87`, `:245-247` |
| Client state init | `startOpenRole()` → `state.openingRole = {title:"", department_id:"", country_id:"", headcount:1, recruiter_id: me if I am in journey.recruiters else "", busy:false}` | `static/src/js/hiring_requests_p3.js:25-32` (a `patch(PbHiringBoard.prototype)` `:23`) |
| Template | `pb_hiring.P3Overlays`, dialog `t-if="state.openingRole"`, eyebrow "OPEN A ROLE", title "Five things, and the role exists." | `static/src/xml/hiring_requests_p3.xml:179-205` |
| Fields | title* (input), department* (`state.departments` from `get_board`), country (`state.journey.countries` = ALL `res.country`, `journey.py:695`), seats 1–500, "Who recruits it?" (`state.journey.recruiters`; empty = "The hiring rule for the country decides") | `hiring_requests_p3.xml:194-198` |
| Option sources | `get_board()` → `departments`; `journey_options()` (`journey.py:687-705`, extended `facade_p3.py:466-479`: `recruiters` = active internal members of `group_hiring_user` in my companies, `departments`, `me`) | `static/src/js/hiring_board.js:365-380` |
| Client validation | title trimmed + department, else warning toast "A role needs a name and a department." | `hiring_requests_p3.js:34-40` |
| RPC | `this.act("new_role", {title, department_id:Number, country_id:Number||false, headcount:Number||1, recruiter_id:Number||false}, {reload:false})` → `orm.call("pb.hiring","act",[verb,payload])` | `hiring_requests_p3.js:42-47`; board `act` `hiring_board.js:865-882` (F2 patch also follows client actions `hiring_f2.js:323-327`) |
| Server | `_act_new_role(payload)`: gate `_can_recruit()` else AccessError "Opening a role is for the hiring team…"; title+dept else UserError; vals `{title[:120], department_id, company_id=(dept.company_id or env.company), headcount clamp 1..500, country_id?, recruiter_id?, requested_by_id=my employee?}`; `pb.hiring.requisition.create(vals)` (as the user → all create side effects §1.3) | `facade_p3.py:279-306` |
| Returns | `{id, name, note: "%s is set up. Publish it, add candidates, or ask a manager for the hiring request."}` (note shown as success toast by `act`) | `facade_p3.py:304-306` |
| After | `state.openingRole=null; await this.load(); await this.openRole(res.id, {tab:"board"})` → `get_requisition(id)` and role page on its Board tab | `hiring_requests_p3.js:49-53`; `openRole` `hiring_board.js:795-815` |
| Esc / Enter | `onSheetKey(ev, 'openingRole')` | `hiring_requests_p3.xml:183` |
| Tests | `TestOpenARole` `tests/test_requests_p3.py:167-217` (setup/none, stages + form prefilled, open-for-candidates, confidential, publish from setup) | |

The dialog does NOT set: role_type (default new_role), location, reports-to, budget, steps, advert, form choice,
confidentiality. Everything else comes from create side effects.

---

## 3–4. Headline facts for stages and interviews (read first)

Paths relative to `pb_hiring/` unless prefixed.

1. **There is no per-role stage ORDER and no per-role stage NAME.** A role holds only a *set* of visible
   stages (`pb_visible_stage_ids`, Many2many, `models/board_p1.py:152`). Order is always the global
   `hr.recruitment.stage.sequence` (`models/board_p1.py:197-199`). Rename is global ("Renamed to %s
   everywhere.", `models/board_p1.py:1121`). Reorder is global (`models/board_p1.py:1133-1146`).
2. **A preset is matched exactly once — in `create()` of the role** (`models/board_p1.py:159-166`).
   Changing the role's department/country later never re-matches (no other caller of
   `_pb_default_stage_ids` besides create and the upgrade filler `_pb_fill_visible_stages`,
   grep-verified). Department is required on the role (`models/requisition.py:130-131`), country is not
   (`models/requisition.py:136`).
3. **The real precedence is 5 levels, not 4**: country rule's "Stage set" (`countries_f2.py:205-211`)
   → dept+country preset → dept preset → country preset → Standard preset → `_standard_stages()` → every
   open stage. The board/set-up copy only describes the middle four (`static/src/xml/hiring_setup.xml:104`).
4. **"Named templates" already half-exist**: a non-standard preset with *no* department and *no* country
   is never returned by `_match` (`models/board_p1.py:128-143`) — it is reachable only by being picked as a
   country's "Stage set" (`countries_f2.py:85-88`). The 3 DEMO presets ("DEMO Field roles", "DEMO Tech
   roles", "DEMO Commercial roles") are exactly that shape (`migrations/19.0.2.11.0/post-review.py:42-56`).
   But the set-up screen cannot create one: `preset_save` without `id` refuses "Pick a department, a
   country, or both." (`models/board_p1.py:1165-1166`).
5. **Every stage-shaping verb is talent-lead only** (`_require_write` = Talent lead or Head of hiring,
   `models/pb_hiring.py:94-97,134-140`) — including the per-role `role_stages`
   (`models/board_p1.py:1005`). A Recruiter (`group_hiring_user`) cannot show/hide a column on their own
   role today (proved for `preset_save`/`stage_rename` by `tests/test_stages_p1.py:171-177`).
6. **Nothing per-role or per-stage holds default interviewers, default format or default length**
   (grep §4.6). The closest things: `pb.hiring.step.owner_id` (ONE `res.users`, "Who runs it",
   `models/requisition.py:62-63`) — captured at request time but never used to pre-fill the panel; and two
   company-wide parameters (`pb_hiring.interview_duration`=45, `pb_hiring.phone_minutes`=30).

---

## 3. Stage machinery

### 3.1 The global stage list — `hr.recruitment.stage` (extended, not a new model)

Extension classes: `models/journey.py:236` (`HiringStage`), `models/stage_add.py:47`
(`HiringStageOwnKeys`), `models/interview_lock.py:64` (`HiringStageLock`).

| Field | Type | Def. | Notes |
|---|---|---|---|
| `pb_key` | Selection(`STAGES` + `OWN_KEYS`) | none, `index=True, copy=False` | `models/journey.py:238`; 12 spare keys `own_1..own_12` added `models/stage_add.py:33,50` (`ondelete set null`). **A row with no key is invisible to every Hiring list** (`models/stage_add.py:4-8`). |
| `pb_family` | Selection open/done/closed | compute `_compute_pb_family`, `store=True` | `models/journey.py:239-243`; own keys forced `'open'` `models/stage_add.py:52-59` |
| `pb_always_on` | Boolean | same compute, stored | `models/journey.py:244-245`; `ALWAYS_ON = {screening, shortlist, offer, post_offer, joined} ∪ OUTCOMES` (`models/journey.py:45`) |
| `pb_meaning` | Char, `translate=True` | — | hover sentence, ≤160 chars enforced in verb (`models/board_p1.py:1127`) |
| stock `sequence`, `fold`, `hired_stage`, `job_ids`, `template_id` | stock | | vendored copy `hr_recruitment/models/hr_recruitment_stage.py:13-25` (repo snapshot is older than server — NOT VERIFIED against server) |

- The 17 product rows: `STAGE_ROWS` `models/journey.py:20-38` (key, English name, sequence, family).
  `OUTCOMES` = closed family (`:41`). `HIDDEN_BY_DEFAULT = {'reference', 'discussion_3'}` (`:47`).
- Seed/repair: `_ensure_journey_stages()` `models/journey.py:298-347` — creates missing rows, renames only
  rows still carrying an `OLD_NAMES` word, sets sequence once per `STAGE_SET_VERSION='2'` (`:180-181`),
  forces `fold = key in OUTCOMES`, `hired_stage = key=='joined'` (`:313`). Called from `seed_journey`
  (`models/journey.py:812-818`).
- One lookup by key: `_pb_stage(key)` `models/journey.py:256-261`.
- **`job_ids` is NOT used by the board.** Only `workflow_contract.py:163-164`, `hr_applicant_ext.py:113,173,218`,
  `offer_closure.py:234` filter on it. The board uses `pb_key != False` everywhere.

**How stages are flagged as interview stages — there is no flag field.** It is a hard-coded tuple:
`ROUND_KEYS = ('phone', 'discussion_1', 'discussion_2', 'discussion_3')` (`models/hiring_common.py:347`).
Grep for `is_interview|interview_stage|pb_is_interview` in models: no hits. Consequence: a company-added
`own_N` stage can never be an interview round (`_pb_rounds` only lists `ROUND_KEYS`,
`models/scorecards_p5.py:322-323`), though it can hold a step (below) and therefore a scorecard.
`FINAL_KINDS = ('final', 'panel')` (`models/hiring_common.py:307`) decides the "final" round by step kind.

### 3.2 `pb.hiring.stage.preset` (`models/board_p1.py:75-143`, + `models/scorecards_p5.py:261-266`)

`_order = 'is_standard desc, sequence, id'` (`:78`).

| Field | Type | Required | Default | Line |
|---|---|---|---|---|
| `name` | Char, `translate=True` | yes | — | `:80` |
| `company_id` | M2o res.company, index | yes | `self.env.company` | `:81-83` |
| `department_id` | M2o hr.department, index, `ondelete='cascade'` | no | — | `:84-85` |
| `country_id` | M2o res.country, index | no | — | `:86` |
| `stage_ids` | M2m hr.recruitment.stage, rel `pb_hiring_preset_stage_rel(preset_id, stage_id)` | no | — | `:87-89` |
| `sequence` | Integer | no | 10 | `:90` |
| `active` | Boolean | no | True | `:91` |
| `is_standard` | Boolean, `readonly=True` | no | False | `:92-94` |
| `scorecard_family` | Selection `ROLE_FAMILIES` | no | — | `models/scorecards_p5.py:264-266` |

- `stage_ids` semantically holds only the *optional* open columns; always-on stages are shown anyway.
  Server-side `preset_save` filters to `pb_family == 'open'` (`models/board_p1.py:1152-1153`).
- Methods:
  - `_standard_stages()` `:96-100` — every `open` stage minus `HIDDEN_BY_DEFAULT`, by sequence.
  - `_ensure_standard()` `:102-120` — one Standard per company, name 'Standard' (+ vi_VN 'Tiêu chuẩn'
    `:58,116-118`), idempotent; called by `seed_journey` (`models/journey.py:817`) and migration
    `migrations/19.0.2.0.0/post-migrate.py:23`.
  - `_match(company, department=None, country=None)` `:122-143` — sudo; tries
    `[dep & ctry]` → `[dep & country_id=False]` → `[department_id=False & ctry]`, each over
    `company_id=company, is_standard=False`, `order='sequence,id', limit=1`; else the company's Standard.
    **No priority field other than `sequence`; ties by id.**
- Security: read for `base.group_user`, full for Talent lead + `base.group_system`
  (`security/ir.model.access.csv:102-104`); company rule `rule_stage_preset_company`
  (`security/pb_hiring_security.xml:466-470`, noupdate).
- `scorecard_family` on the preset: **no UI edits it** (grep: only field def and
  `models/scorecards_p5.py:281-285` read it). It is copied to the role on create using `_match` — i.e.
  ignoring the country rule's Stage set (inconsistent with §3.3).

### 3.3 When/how a preset is applied to a role

```python
# models/board_p1.py:159-166  (HiringRequestColumns.create)
records = super().create(vals_list)
for rec in records:
    if not rec.pb_visible_stage_ids:
        rec.sudo().write({'pb_visible_stage_ids': [(6, 0, rec._pb_default_stage_ids())]})
```
- Only on **create**, only if the caller did not pass `pb_visible_stage_ids`. No onchange, no
  on-open, no on-write re-match. Passing `pb_visible_stage_ids` in create vals skips the preset entirely
  (the seam a studio can use to write a picked template).
- `_pb_default_stage_ids()` chain:
  1. `countries_f2.py:205-211` override: `rule = self._pb_country_rule()` (`countries_f2.py:180-186`:
     `pb.hiring.country.rule.rule_for(company, country or company.country_id)`); use
     `rule.stage_preset_id.stage_ids` if preset active, same company, non-empty.
  2. base `models/board_p1.py:168-180`: `_match(company, department, country)` → its `stage_ids`, else
     `_standard_stages()`, else every open stage. "Never empty".
- Also on create (separate override, `models/scorecards_p5.py:277-286`): copies `preset.scorecard_family`
  onto the role if the role has none (uses `_match`, not the country rule).
- Upgrade filler: `_pb_fill_visible_stages()` `models/board_p1.py:182-190` (called from
  `models/journey.py:818` and `migrations/19.0.2.0.0/post-migrate.py:24`).
- Test proving "existing roles untouched, new role takes country Stage set":
  `tests/test_rfit_f2.py:285-297`.
- Country "Stage set" is chosen on the Countries card: verb `country_save` with `field='preset'`
  (`models/facade_f2.py:368-373`, gated by `_f2_rule` → `_require_write` `:244-246`); choices list =
  company's non-standard presets (`models/facade_f2.py:220-221,236`).

### 3.4 `pb_visible_stage_ids` on the role

```python
# models/board_p1.py:152-157
pb_visible_stage_ids = fields.Many2many('hr.recruitment.stage', 'pb_hiring_req_visible_stage_rel',
    'requisition_id', 'stage_id', string='Columns this role shows', help=...)
```
- Plain stored M2m (no compute). `copy` not set → framework default for Many2many (copied on duplicate) —
  NOT VERIFIED on server build.
- Effective board set: `_pb_board_stages()` `models/board_p1.py:192-199` = every keyed stage ordered by
  `sequence,id`, filtered to `id in pb_visible_stage_ids or pb_always_on`.
- **Writers (complete, grep-verified):**

| Writer | Where | What |
|---|---|---|
| role create | `models/board_p1.py:163-165` | preset fill (6,0) |
| upgrade filler | `models/board_p1.py:183-189` | (6,0) on empty roles |
| verb `role_stages` | `models/board_p1.py:1002-1019` | (6,0) of computed ids |
| verb `stage_add` | `models/stage_add.py:102-105` | (4,new) on every role that shows the stage before it (all roles if that one is always-on) |
| verb `stage_remove` | `models/stage_add.py:159-161` | (3,stage) on every role |
| tests only | `tests/test_registers_p9.py:186-187` | |

- **Readers:** board `_board` `models/board_p1.py:626`, home funnel `:444`, set-up "roles using" `:1034`,
  Advance `_pb_next_stage` `models/journey.py:443` (Advance skips hidden stages), rounds list
  `models/scorecards_p5.py:322`, registers `models/registers_p9.py:139,269,313` (refuses a register bulk
  move into a stage a role does not show, `:290-321`), filters `models/filters_w3.py:744`.
- Hidden-but-occupied stages still draw: client `columns` getter keeps `s.visible || s.count`
  (`static/src/js/hiring_board.js:1684-1696`), caption "Hidden for this role — shown until it is empty"
  (`static/src/xml/hiring_board_p1.xml:122`).

### 3.5 Verb `role_stages` + "Show a hidden stage"

```python
# models/board_p1.py:1002-1019
def _act_role_stages(self, payload):
    req = self._get(payload)            # browse requisition_id|id, ensure_one (models/pb_hiring.py:923-927) — no check_access
    self._require_write()               # Talent lead / Head of hiring only
    # payload: stage_ids (full replace, filtered to family 'open')  OR  add_ids / remove_ids (delta, unfiltered)
    if not ids: raise UserError("A role needs at least one working column.")
    req.sudo().write({'pb_visible_stage_ids': [(6, 0, ids)]})
    return {'id', 'note'}
```
- Note the asymmetry: full-replace mode filters to `open`; add/remove mode does not filter family.
  Removing an always-on stage is a no-op in effect (always-on shows regardless).
- Client ("Show a hidden stage"), add-only:
  - Ghost column button, shown when `board.can_setup and hiddenStages.length`
    (`static/src/xml/hiring_board_p1.xml:132-137`).
  - `hiddenStages` = `family==='open' && !visible && !always_on` (`static/src/js/hiring_board.js:1708-1710`).
  - `startShowStages` / `toggleShowStage` / `saveShowStages` → `act("role_stages", {requisition_id, add_ids})`
    (`static/src/js/hiring_board.js:2030-2045`).
  - Dialog markup `static/src/xml/hiring_board_p1.xml:493-516` ("Only this role changes. Other roles keep
    their own columns.").
  - **No client path uses `remove_ids` or `stage_ids` for a role** (grep `remove_ids` in `static/src/js`:
    none). Hiding a column on one role has no UI today.
- `board.can_setup` = `_can_write()` (`models/board_p1.py:458,666`).
- **Tests: none** for `role_stages` in `pb_hiring/tests` (grep).

### 3.6 Global stage verbs (set-up) — all `_require_write`

| Verb | Server | Payload → return | Effect |
|---|---|---|---|
| `stage_rename` | `models/board_p1.py:1110-1121` | `{stage_id, name}` → `{id, old, note}` | global name, ≤60 chars |
| `stage_meaning` | `:1123-1131` | `{stage_id, meaning}` → `{id, old, note}` | ≤160 chars |
| `stage_reorder` | `:1133-1146` | `{ids}` → `{note}` | `sequence = band[family] + (i+1)*10`, bands open 0 / done 1000 / closed 2000 |
| `stage_add` | `models/stage_add.py:65-107` | `{name, after_stage_id}` → `{id, key, note}` | new row with next free `own_N`; after must be `open`; unique name; reorders via `stage_reorder`; (4) into presets holding `after` and roles showing `after` |
| `stage_remove` | `models/stage_add.py:137-170` | `{stage_id}` → `{id, used, total, note}` | only `own_*`; refuses if candidates sit there or an automation rule names it; (3) from presets + roles; key retired in ICP `pb_hiring.retired_stage_keys` if referenced (`:116-135,163-165`) |
| `preset_save` | `models/board_p1.py:1148-1181` | edit `{id, stage_ids, name?}` / new `{department_id?, country_id?, name?, stage_ids?}` → `{id, note}` | new requires dept or country; refuses duplicate (company, dept, country); empty `stage_ids` on new → `_standard_stages()` |
| `preset_delete` | `:1183-1194` | `{id}` → `{saved, note}` | refuses Standard; `saved` dict used for Undo |
| `set_switch` | `:1196-1203` | `{key, on}` | whitelist `SWITCHES` `:60-69` |

Dispatcher: `pb.hiring.act(verb, payload)` → `_act_<verb>` (`models/pb_hiring.py:604-616`).
Setup read: `get_setup()` `models/board_p1.py:1022-1101` (needs `_can_read`), extended by
`models/stage_add.py:172-179` (`own`, `own_stages {used,total}`) and `models/facade_p5.py:416-447`
(scorecards). Workflow Studio reaches `stage_add/stage_remove/stage_rename` through
`models/workflow_contract.py:144-153,263-278` (same `_require_write`).

### 3.7 Who may show/hide/reorder/move

| Helper | Line | Who |
|---|---|---|
| `_can_read` | `models/pb_hiring.py:79-83` (+cover `models/pb_hiring_a3.py:45-57`) | any hiring group, request raisers, covers |
| `_can_write` / `_require_write` | `models/pb_hiring.py:94-97,134-140` | `group_hiring_manager` ("Talent lead") or `group_hiring_admin` ("Head of hiring") — `security/pb_hiring_security.xml:40-60` |
| `_can_recruit` / `_require_recruit` | `models/pb_hiring.py:103-131`, cover-aware `models/pb_hiring_a3.py:59-95` | Recruiter (`group_hiring_user`) and up, or a cover for THIS role's recruiter |
| `_can_move` / `_require_move` | `models/board_p1.py:213-231` | recruiters/lead; line managers only if switch `pb_hiring.line_managers_move` on |
| `_is_hiring_reader` | `models/facade_p4.py:53-60` | hiring group, or cover of this role |

Show/hide per role, every global stage verb, preset verbs, round-scorecard and role-family verbs:
**`_require_write` only.**

### 3.8 `pb.hiring.step` (`models/requisition.py:40-82`, + `models/scorecards_p5.py:253-258`)

`_description = 'Hiring stage'`, `_order = 'requisition_id, sequence, id'`.

| Field | Type | Req. | Default | Line |
|---|---|---|---|---|
| `requisition_id` | M2o role, cascade | yes | — | `:53-55` |
| `sequence` | Integer "Order" | | 10 | `:56` |
| `name` | Char "What happens" | yes | — | `:57` |
| `kind` | Selection `STEP_KINDS` (screen/call/interview/test/panel/final/other, `models/hiring_common.py:219-227`) | yes | `'interview'` | `:58-59` |
| `owner_id` | M2o res.users "Who runs it", internal only | | — | `:60-61` |
| `stage_id` | M2o hr.recruitment.stage "Which stage it puts them on" | | — | `:66-69` |
| `days_expected` | Integer | | 3 | `:70-73` |
| `notes` | Text | | — | `:74` |
| `company_id` | related stored | | | `:75-77` |
| `scorecard_id` | M2o pb.hiring.scorecard, set null | | — | `models/scorecards_p5.py:256-258` |

- Role side: `step_ids = One2many(..., copy=True)` (`models/requisition.py:199-200`).
- Meaning: a planned round. Booking an interview with `step_id` moves the candidate to `step.stage_id`
  (`models/interview.py:795-810`); `interview.kind` computes from `step.kind` (`models/interview.py:239-244`);
  the step's `scorecard_id` beats every rule (`models/scorecards_p5.py:300-301`); Advance prefers
  `step.stage_id` (`models/journey.py:436-437`).
- **Steps are NOT kept in sync with visible stages.** A step can point at a hidden stage; a visible round
  column can have no step.
- **Who creates steps (complete):**
  - Raise-a-request form, step 2 "interviews": up to 3 rows `{owner_id, focus}` → step
    `Discussion N`, `owner_id`, `notes=focus`, `stage_id=discussion_N` (`models/journey.py:739-748`;
    client `static/src/js/hiring_board.js:898,907` requires an interviewer + focus per discussion).
  - Manager request page / Details tab focus lines → `_save_focus` (`models/requests_p3.py:821-840`),
    no owner; verb `request_steps` (`models/facade_f2.py:590-600`).
  - First scorecard pick for a round column → `_pb_round_step(stage_key)` (`models/scorecards_p5.py:333-348`),
    kind `call` for phone else `interview`.
  - Backend form list (`views/hiring_views.xml:151-160` + `views/interview_views.xml:453-462`).
- `get_requisition` exposes steps as `{id, name, kind, kind_label, owner (name only), stage (name), days}`
  (`models/pb_hiring.py:471-478`) — **no `owner_id`**.

### 3.9 Stage log (`models/stage_log.py`)

`pb.hiring.stage.log` (`:25-47`): `applicant_id` (req), `job_id`, `requisition_id`, `from_stage_id`,
`to_stage_id`, `at` (req, now), `by_user_id`, `company_id`. Ledger only; written by
`note_move(applicant, from_stage_id, to_stage_id)` (`:56-73`) from an `hr.applicant.write` hook in a
savepoint (docstring `:11-19`; housekeeping moves skip via `pb_no_stage_log` context,
`models/journey.py:362`). Readers: typical days `_avg_days` (`models/board_p1.py:678-703`), Activity tab
(`:705-719`), timeline (`:965-968`), `_stage_referenced` (`models/stage_add.py:120-122`). Keyed by
`job_id`, not by the role's stage set — per-role stage changes do not touch it.

### 3.10 `board_catalogue.py` — not stage machinery

`models/board_catalogue.py` is the **job-board** catalogue (channels, feeds, LinkedIn slots). Its
`STAGES` (`:20-21`) are provider *onboarding* states (`not_started/requested/in_review/response_received`),
unrelated to hiring stages. `tests/test_board_catalogue.py` (`:44-187`) tests feeds/onboarding only.
Nothing to reuse for step 4.

### 3.11 Existing UI that edits presets or stages

**Hiring set-up** (`static/src/js/hiring_setup.js`, `static/src/xml/hiring_setup.xml`), loaded by
`orm.call("pb.hiring","get_setup")` (`hiring_setup.js:65-75`), all writes through
`call(verb, payload, {undo})` → `orm.call("pb.hiring","act",[verb,payload])` then reload + 5 s Undo toast
(`hiring_setup.js:77-104`).

| UI | JS | XML | Verb |
|---|---|---|---|
| Click name to rename | `startRename/saveRename` `:142-163` | `:80` | `stage_rename` (undo = rename back) |
| Meaning box | `saveMeaning` `:165-171` | — | `stage_meaning` |
| Add a stage | `startAddStage/saveAddStage` `:186-202` | `:61-73` | `stage_add` |
| Remove company stage | `askRemoveStage/removeStage` `:204-210` | `:89` | `stage_remove` |
| Drag reorder (within family) | `useSortable` `:46-55`, `onReorder` `:212-232` | list `t-ref="stages"` `:75` | `stage_reorder` |
| Preset matrix cell toggle | `toggleCell` `:239-247` | `:119-133` | `preset_save {id, stage_ids}` |
| Add preset (dept/country) | `startAdd/saveAdd` `:249-262` | `:106-117` | `preset_save {department_id, country_id}` |
| Remove preset | `removePreset` `:264-268` | `:130` | `preset_delete` (undo = `preset_save {...saved}`) |
| Preview as a board | `togglePreview/previewColumns` `:271-288` | `:129,136-145` | client-only |

- Matrix columns = `optionalStages` (open & not always-on, `hiring_setup.js:114`).
- **Preset rename has no UI** (server accepts `name` on edit, `models/board_p1.py:1159-1160`).
- **Cannot create a named (no dept/no country) preset from UI** (server refuses, `models/board_p1.py:1165-1166`).
- Preview is a pure client re-draw — a reusable precedent for a step-4 "how the board will look" panel.

**Role board**: only "Show a hidden stage" (add) — §3.5. **Role Details → Rounds and scorecards**
(`static/src/xml/hiring_p5.xml:102-124`): kind-of-role segmented control → `role_family`, per-round
select → `round_scorecard` (`static/src/js/hiring_p5.js:285-310`); disabled unless `state.canWrite`.
**Countries card**: Stage set picker → `country_save field='preset'` (`models/facade_f2.py:368-373`).

### 3.12 Per-role order / rename — answer

- Per-role **visibility**: yes (`pb_visible_stage_ids`).
- Per-role **order**: **no** (global `sequence` only; `_pb_board_stages` re-sorts by sequence,
  `models/board_p1.py:197`).
- Per-role **rename**: **no** (global `name`, translate=True).
- Adding a stage "for this role only": **no** — `stage_add` creates a global row (max 12 company stages,
  `models/stage_add.py:33,87-90`) and pushes it onto every role/preset that shows the previous stage.

### 3.13 Tests and fixtures

- `tests/test_hiring.py:39-71` `HiringCase`: `self.company`, `self.boss`, `self.head`, `self.dept`;
  `_requisition(**extra)` creates a role (sudo) with dept, title, headcount 2, budget 100.
- `tests/test_stages_p1.py` (`TestRecruitStages(HiringCase)`, tag `recruit_p1`):
  - `test_01` (`:28-47`) 17 seeded rows match `STAGE_ROWS`; no keyless stage; stock xmlids gone; joined
    hired, cv_reject folded.
  - `test_02` (`:50-68`) seed idempotent; client rename + sequence survive `_ensure_journey_stages`; wave-2
    name is renamed.
  - `test_03` (`:71-104`) stock stage retired silently, people moved, no mail, no log row.
  - `test_04` (`:107-145`) **preset precedence**: dept+country → dept → country → Standard; Standard
    hides discussion_3; emptied Standard still yields non-empty columns; always-on keys present in
    `_pb_board_stages()`.
  - `test_12` (`:148-180`) `preset_save` create/edit/empty, `preset_delete` returns `saved`; Recruiter gets
    `AccessError` on `preset_save` and `stage_rename`; Talent lead may rename. Helper `_user(login, *groups)` `:148-153`.
  - `test_13` (`:183-205`) set-up card keys/order and no dead-end actions; `test_14`/`15` naming + menus;
    meanings ≤160 chars (`:241-252`).
- `tests/test_board_p1.py` (`TestRecruitBoard(InterviewCase)`): setUp makes 3 applicants on
  shortlist/phone/cv_reject (`:19-31`); `_line_manager()` `:33-40`; `test_05` (`:47-64`) board counts add
  up, `role_glance` keys, visible stages have meanings; `test_06*` moves/undo/log rows; `test_07` line
  manager switch; `test_09` done with opinions missing; `test_10` timeline; `test_11` first look.
- `tests/test_rfit_f2.py:285-297` country Stage set applies to new roles only.
- `tests/test_requests_p3.py:176` role created via request has stages pre-filled.
- `tests/test_board_catalogue.py` — job boards only (see 3.10).
- Stage add/remove/reorder are tested from Workflow Studio, not here:
  `pb_lifecycle/tests/test_workflow_studio.py:1941-1983` (add after shortlist, joins presets, survives
  seed, rename + reorder), `:2529-2560` (remove only own stages, busy refusal, AccessError for designer).
- **No test for `role_stages`.**

---

## 4. Interviews

### 4.1 `pb.hiring.interview` (`models/interview.py:58-230`; extensions `scorecards_p5.py:351-398`, `interview_lock.py:157-197`, `journey.py:630-637`)

| Field | Type | Default / rule | Line |
|---|---|---|---|
| `requisition_id` | M2o role, req | | `:63-65` |
| `applicant_id` | M2o, req | | `:66-68` |
| `step_id` | M2o pb.hiring.step "Which stage" | | `:71-74` |
| `round_no` | Integer, readonly | 0 → counted on create (non-cancelled/rescheduled interviews of this applicant + 1) | `:80-84,302-325` |
| `kind` | Selection `STEP_KINDS`, req, stored compute from `step_id.kind`, `precompute` | `'interview'` fallback | `:95-97,239-244` |
| `start` | Datetime, req | must not be >5 min in past on create | `:99-100,293-302` |
| **`duration_minutes`** | Integer, req | `number(env,'pb_hiring.interview_duration',45)` | `:101-104` |
| `stop` | stored compute `start + max(5, duration or 45)` | | `:105-106,246-253` |
| **`mode`** | Selection `INTERVIEW_MODES` = `in_person`/`video`/`phone` ("In person"/"On a video call"/"On the phone", `models/hiring_common.py:265-269`) | `'in_person'`, req | `:107-108` |
| `location` | Char | | `:109-111` |
| **`panel_employee_ids`** | M2m **hr.employee**, rel `pb_hiring_interview_panel_rel` | constraint: ≥1 while scheduled `:327-335` | `:113-115` |
| `recruiter_id` | M2o res.users | schedule: payload or `req.recruiter_id` | `:116-117` |
| `videocall_url`, `invites_pending`, `video_link_sent_at` | | Meet/hand-typed link | `:136-147` |
| `transcript_url`, `transcript_attachment_id` | | hiring team only | `:152-156` |
| `state` | scheduled/done/no_show/cancelled/rescheduled | `'scheduled'` | `:181-183`; values `models/hiring_common.py:254-260` |
| `feedback_ids`, `feedback_due_at`, `feedback_in/total/late`, `recommendation_avg` | | | `:208-218` |
| `debrief_notes`, `decision` (select/hold/reject), `decided_on` | | debrief only for `FINAL_KINDS` | `:220-224` |
| `scorecard_id` | M2o pb.hiring.scorecard | stamped on create | `models/scorecards_p5.py:354-367` |
| `pb.hiring.reschedule` (history row) | | | `:1113-1151` |

Key methods: `schedule(values)` `:407-469` (public, coerced; panel required, `start` required;
`duration_minutes = payload or param 45`; `mode = payload or 'in_person'`; `step_id`, `kind`, `scorecard_id`
optional; hand-typed http(s) location with mode video becomes `videocall_url`) → `_after_scheduled`
`:471-496` (feedback due, calendar event, `_mint_feedback` one `pb.hiring.feedback` per panel employee
`:769-793`, stage move from step `:795-810`, invites). `reschedule(values)` `:814+` copies panel,
duration, mode. Lock override `interview_lock.py:181-197` refuses booking a step whose stage move would be
blocked by an un-resulted past interview (switch `pb_hiring.interview_lock`).

### 4.2 Panel / interviewer opinions — `pb.hiring.feedback` (`models/panel_feedback.py:84-158`)

One row per panel member per interview. `interview_id` (req), `panel_employee_id` (hr.employee, req),
`panel_user_id` (computed stored), related `applicant_id`/`requisition_id`, `token`, `due_at`, `state`
pending/submitted/expired, legacy `ratings_json`/`recommendation`, `notes`, `scorecard_id` (`:131-132`),
`answers_json`, `decision` (yes/maybe/no/hold, `models/hiring_common.py:314-319`), proxy stamps
`entered_by_user_id/entered_via/entered_on`, chase stamps `invited_at/ask_sent_at/reminder_count/
last_reminded_at/lead_told_at`. `_ensure_scorecard()` `:284-292` falls back to the interview's card /
`_pb_default_scorecard()`. `pb.hiring.criterion` (`:47-81`) = legacy scored lines (Set-up "Scorecards"
card originally pointed at its action, `models/board_p1.py:1065-1067`, now replaced by P5 editor
`models/facade_p5.py:440-444`).

There is **no separate "panel" model** and **no interviewer pool per role**: interviewers are the
`panel_employee_ids` of each interview.

### 4.3 Scorecard models (`models/scorecards_p5.py`)

- `pb.hiring.scorecard` (`:95-122`): `name` req, `sequence` 10, `company_id` req, `family`
  (`SCORECARD_FAMILIES`: recruiter_review/tech/non_tech/operations/gtm/other, `models/hiring_common.py:326-333`)
  req default `other`, `applies_to` (`SCORECARD_ROUNDS`: any_round/phone/discussion_1..3/final,
  `:338-345`) req default `any_round`, `intro`, `part_ids`, `active`, `is_default`, `seed_key`.
  Five seeds per company `SEEDS` `:37-77`, `_ensure_seeds` `:125-152`.
- `pb.hiring.scorecard.part` (`:224-247`): `scorecard_id`, `sequence`, `kind`
  (text/rating/line/yes_no, `models/hiring_common.py:350-355`), `prompt` req, `help`, `required`,
  `criterion_id`.
- Role field `scorecard_family` (`ROLE_FAMILIES` = families minus recruiter_review,
  `models/hiring_common.py:335`) `models/scorecards_p5.py:272-275`.

### 4.4 How the scorecard for a round is chosen (exact)

```python
# models/scorecards_p5.py:297-304
def _pb_scorecard_for(self, step=None, stage_key=None, kind=None):
    if step and step.scorecard_id and step.scorecard_id.active:
        return step.scorecard_id                                   # 1. talent lead's pick on the step
    return self.env['pb.hiring.scorecard']._resolve(
        self.company_id, self.scorecard_family,
        self._pb_round_key(step=step, stage_key=stage_key, kind=kind))
```
`_pb_round_key` (`:288-295`): `step.stage_id.pb_key` or `stage_key`; if in `ROUND_KEYS` → that key;
else if step.kind or kind in `FINAL_KINDS` → `'final'`; else `'any_round'`.

`_resolve(company, family, round_key)` (`:177-202`), first hit by `sequence,id`, within company:
1. if `round_key=='phone'`: `family='recruiter_review'`
2. if family: `family & applies_to=round_key` (if round_key) → `family & applies_to='any_round'` → `family`
3. `is_default=True`
4. `family != 'recruiter_review'`
5. anything.

On interview create (`:359-367,375-384`): `stage_key` = **applicant's current stage at create time**
(stamped before `_after_scheduled` moves them), overridden by `step.stage_id.pb_key` when a step is
given. Changeable until the first submitted opinion: `_pb_set_scorecard` `:386-398` (verb
`interview_scorecard`, `models/facade_p5.py:358-362`, `_require_recruit`).
Test: `tests/test_interviews_p5.py:83-118`.

Per-round pick storage: a step (created on demand by `_pb_round_step`, `:333-348`) carrying
`scorecard_id`; listing `_pb_rounds()` `:306-331` = role's steps + visible `ROUND_KEYS` columns without a
step, sorted by `ROUND_KEYS` order.

### 4.5 Where interviewers are picked today, and defaults

- **Schedule sheet** (board): `startSchedule(candidate)` `static/src/js/hiring_board.js:1119-1153` loads
  `get_requisition` → form `{steps, panel_people, step_id:"", start: defaultStart(), duration_minutes: 45,
  mode: "in_person", location: "", panel: []}`. Panel picker: `panelChoices` (first 40 / folded search),
  `togglePanel` `:1157-1184`. Save → `act("schedule", {..., panel_employee_ids})` `:1188-1209`.
  Markup `static/src/xml/hiring_board.xml:528-590` (length box `:549-552`, step select `:553-561`,
  mode select from `state.modes` `:563-567`).
- P5 override (`static/src/js/hiring_p5.js:222-277`): adds scorecard select + Google state from
  `get_schedule_defaults`; called **once** on open (`:226`) — changing the step in the sheet does not
  re-resolve the scorecard default (no other caller, grep).
- `panel_people` = up to 600 `hr.employee` of the role's company, `{id, name, role, fold}`
  (`models/pb_hiring.py:578-597`, exposed `:482-483`).
- **Defaults that exist:** panel = empty; length 45 hard-coded in JS (`hiring_board.js:1147`) and param
  `pb_hiring.interview_duration`=45 server-side (`data/hiring_params.xml:52-56`,
  `models/hiring_common.py:40,126`); mode `in_person` (JS + field default); recruiter-review email
  "duration" from `pb_hiring.phone_minutes`=30 (`models/hiring_common.py:63,89`;
  `models/facade_p5.py:141`, `models/comms_p8.py:838-841`) — used only in email text, not as an interview
  length.
- **Step owner is not a panel default.** `step.owner_id` (res.users) is set by the raise form
  (`models/journey.py:739-748`) and shown as text in Rounds (`static/src/xml/hiring_p5.xml:116`) and as
  "Panel · <step>" in the privacy register (`models/privacy_p4.py:344-349`), but nothing maps it into
  `panel_employee_ids` (grep `owner_id`).
- **Booking link** (`models/booking.py`): `pb.hiring.booking` has its own `panel_ids` (hr.employee, req),
  `duration` default 45 (15–180), its own `mode` selection default **`video`** with different labels
  ("Video"/"Phone") (`:32-41,61-67`); `_book` calls `schedule()` **without `step_id`** (`:174-178`) — so no
  stage move and no step scorecard. Opened via `hr.applicant.action_booking_invitation` (`:196-202`,
  `_require_recruit`).
- Interviewer = employee for panel/opinions; recruiter = user. Conversion is by `employee.user_id`.

### 4.6 Per-role / per-stage defaults — grep confirmation (none exist)

Searched `models/` for `(interviewer|panel)*_id(s) = fields`, `duration* = fields`, `minutes* = fields`,
`mode = fields`, `format* = fields`, `default_panel|default_interviewer|default_mode|default_duration`.
Hits only: `pb.hiring.interview` fields (§4.1), `pb.hiring.feedback.panel_employee_id/panel_user_id`,
`pb.hiring.booking.panel_ids/duration/mode`, `joining_p6.py:238 chat_minutes` (pre-join chat, unrelated).
**Confirmed: no field on `pb.hiring.requisition`, `pb.hiring.step`, `pb.hiring.stage.preset` or
`hr.recruitment.stage` holds default interviewers (beyond the single `step.owner_id` user), default format,
or default length.** A new home is needed (natural seam: `pb.hiring.step`, which already carries
`stage_id`, `kind`, `owner_id`, `scorecard_id` and is read by `schedule()` via `step_id`).

### 4.7 `facade_p5.py` methods relevant to interviews

| Method | Signature | Access | Line |
|---|---|---|---|
| `get_schedule_defaults` | `(applicant_id, step_id=None, mode=None)` → `{scorecard_id, scorecards[{id,name,family}], google{connected,organiser,mine}}` (+ `office{tz,country}` from `models/facade_f2.py:559-572`) | `_applicant()` then `_require_recruit(req)` | `:337-356` |
| `_act_interview_scorecard` | `{interview_id, scorecard_id}` | `_require_recruit(iv.requisition_id)` | `:358-362` |
| `get_requisition` (ext.) | adds `rounds`, `scorecard_family`, `role_families`, `scorecard_choices`, `finalists_count`, `google` | only if `_is_hiring_reader(req)` | `:367-383` |
| `_act_role_family` | `{requisition_id, family}` → `{id, before, note}` | `_require_write` | `:385-396` |
| `_act_round_scorecard` | `{requisition_id, step_id? \| stage_key, scorecard_id}` → `{id, step_id, before, note}`; creates step if missing | `_require_write` | `:398-411` |
| `get_feedback_form` / `_act_feedback_proxy` | `(feedback_id)` / `{feedback_id, answers, decision, notes, source}` | `_require_recruit` | `:255-290` |
| `_act_transcript_set/_file/_clear_file` | `{interview_id, url\|data,name}` | `_is_hiring_reader` | `:295-332` |
| `_interview_row` (ext.) | adds scorecard, video, decision counts, feedback rows | — | `:185-212` |
| `get_setup` (ext.) | scorecards editor payload, links, google | via base `_can_read` | `:416-447` |
| scorecard editor verbs `scorecard_save/new/archive/part_save/part_add/part_remove/part_restore/reorder` | | `_require_write` (`_card_of` `:522-528`) | `:530-647` |
| `get_finalists` / `_act_finalist_decide` / `_act_finalist_undo` | | `_is_hiring_reader` / `_applicant(for_move=True)` | `:660-784` |
| `_pb_on_stage_entered(apps, key)` | hook after a move; `phone` → Calendly email | — | `:77-84` |

Base A2 verbs (`models/pb_hiring.py`): `_act_schedule` `:804-814` (`_require_recruit(role)` then
`interview.schedule(payload)`), `_act_reschedule` `:816-822`, `_act_no_show` `:824+`, `_act_mark_done`
`:833+`; `_interview(payload)` `:798-802`.

---

### 4.8 Seams for step 4 / step 5 (facts only, no design)

- Per-role stage set write seam: create-time `pb_visible_stage_ids` in vals bypasses presets
  (`models/board_p1.py:163`); after create, `role_stages` with `stage_ids` (full replace, open only).
- A "template" = `pb.hiring.stage.preset` with no dept/country (already the DEMO shape); saving one needs
  a new verb or a relaxed `preset_save` (current refusal `models/board_p1.py:1165-1166`, duplicate check
  `:1168-1171`).
- Per-role order/rename do not exist anywhere in the data model.
- Per-round settings home candidate: `pb.hiring.step` (+ `scorecard_id` already). `schedule()` already
  receives `step_id` (`models/interview.py:455-456`) but ignores any step defaults for panel/length/mode.

---

## 5–8 and 10–11 preface

Paths relative to `pb_hiring/`.

**Shared conventions**
- Every screen press goes through ONE RPC, `pb.hiring.act(verb, payload)` (`models/pb_hiring.py:604`). It dispatches to `_act_<verb>` (`:612`), and an unknown verb raises a UserError.
- `_get(payload)` (`models/pb_hiring.py:923`) browses the role from `requisition_id` or `id` as the calling user, not as sudo.
- Group constants live in `models/hiring_common.py:17-19`: `GROUP_USER = 'pb_hiring.group_hiring_user'`, `GROUP_MANAGER = '…group_hiring_manager'`, `GROUP_ADMIN = '…group_hiring_admin'`.

---

## 5. Advert / job description

### 5.1 `pb.hiring.jd.template` (class `models/requests_p3.py:110`, `_name` `:117`, NOT in `jd.py`)
| Field | Def | Notes |
|---|---|---|
| `name` | `requests_p3.py:121` | Char, required, `translate=True` |
| `family` | `:122` | Char. A "role family" word (Field, Sales, Tech, Finance), not a department link |
| `body` | `:124` | Html, `translate=True`, `sanitize_attributes=False` |
| `sequence`, `active` | `:126-127` | |
| `company_id` | `:128` | required, default `env.company` |
| `seed_key` | `:131` | readonly. Records which product seed it came from |

- `_for_role(self, req)` (`requests_p3.py:135`) suggests a template. It returns the first company template whose `family` word appears in the role's department name or title, else the company's first template. It scopes by `company_id` only (`:139`).
- The seed `seed_p3(env)` (`requests_p3.py:1701`) creates 4 templates per company: keys `field`, `sales`, `tech`, `finance` (`jd_templates_seed.py:22,77,126,175`). It writes them in en_US and adds vi_VN / id_ID translations when those languages are active. It is idempotent by `(company_id, seed_key)` (`:1709-1712`) and never overwrites a company's own edits.
- Related model `pb.hiring.jd.comment` (`requests_p3.py:149`, `_name` `:151`): `jd_id`, related `requisition_id` and `company_id`, `employee_id`, `author_name`, `body`.

### 5.2 `pb.hiring.jd`: a numbered version of the advert (`models/jd.py:26`)
- Inherits `mail.thread`, `mail.activity.mixin` and `biz.approval.chain.mixin` (`:29-30`). `_approval_transitions = {}` (`:36`), so the approval route is retired. `jd_approval.py:28` sets `_approval_process_key = None`, and `seed_all` returns 0 (`:31`).

| Field | Line | Notes |
|---|---|---|
| `name` | `:38` | computed "`<ref> · advert vN`" (`:100`) |
| `requisition_id` | `:40` | required, cascade |
| `version` | `:45` | readonly. Set automatically to (highest version + 1) in `create` (`:112-123`) |
| `title` | `:47` | required. Defaults to the role's title in `create` (`:120-122`) |
| `body` | `:48` | Html. This is what goes on the careers page |
| `summary` | `:52` | Text. Used in board packs and the referral list |
| `state` | `:56` | `JD_STATES` = `draft` / `final` (`hiring_common.py:214-217`) |
| `approved_on` / `approved_by` | `:59-62` | labelled "Made final on/by" |
| `share_token` | `:65` | `groups='base.group_system'` |
| `shared_with_id`, `shared_on` | `:67-69` | hr.employee and Datetime |
| `template_id` | `:70` | Many2one to `pb.hiring.jd.template` ("Started from") |
| `comment_ids` | `:73` | |
| `company_id` | `:75` | related to `requisition_id.company_id`, stored |
| `is_current` | `:78` | stored compute: `requisition_id.jd_current_id == self` (`:94-97`) |
| `pb_share_url` | `requests_p3.py:170` | compute_sudo. Link is `/hiring/j/<token>` (`:178`) |

**Methods**
- `action_make_final()` (`jd.py:126`): raises if the body is empty (`:129-132`). It writes `state='final'` via `_chain_state_write` (`:134`), then calls `_become_current()` (`:135`). `action_submit` and `action_approve` are aliases of it (`:140-144`).
- `_become_current()` (`jd.py:161`) does the following, each step inside its own savepoint (`_leg`):
  1. stamps `approved_on` / `approved_by` (`:169`);
  2. writes `requisition.jd_current_id = self` (`:177-180`);
  3. writes `job_id.website_description = body` if a job exists (`:181-186`);
  4. sets `advert_stale = True` if the role is already `published` and the version changed (`:189-190`);
  5. adds a note to the role's history (`:191`);
  6. calls `_open_referrals` (`:194-195`).
- `action_new_version()` (`jd.py:146`): sudo-copies title, body, summary and template into a new version and returns a form action.
- `action_share(employee=None)` (`requests_p3.py:202`): falls back to `_jd_manager()` (`jd.py:198`), which is `asked_employee_id`, then `requested_by_id`, then `reporting_manager_id`. It makes a token, writes `shared_with_id` / `shared_on`, mails `pb_hiring.mail_template_jd_share`, creates a to-do and returns `{mailed, who, link}`.
- `_receive_comment(body, name)` (`requests_p3.py:231`): handles a comment posted from the public share page.
- `add_editor_comment(text)` (`jd.py:81`): checks write access plus `_require_recruit`. Called from `premium_records.js:108`.
- `_for_share_token(token)` (`requests_p3.py:191`): returns `(jd, ok|closed|invalid)`.

### 5.3 `jd_current_id` on the role
- Declared at `requisition.py:197`: `fields.Many2one('pb.hiring.jd', string='The advert in use', copy=False, ondelete='set null')`.
- **The only place that writes it is `jd.py:179`**, inside `_become_current`. A grep found no other writer.
- Also on the role: `jd_ids` (`requisition.py:195`), `jd_template_id` (`requests_p3.py:352`, "Advert template") and `advert_stale` (`requests_p3.py:355`).
- `_ensure_advert()` (`requests_p3.py:482`) runs on Publish when the role has no advert in use (`posting.py:90-91`). If the newest draft has a body, it is made final. Otherwise a new version is written from `jd_template_id`, or `_for_role`, plus `requirements`, then made final.
- `_pb_has_final_jd()` (`requisition.py:855`) is the gate that lets referrals open.

### 5.4 Facade verbs and RPCs the client calls (advert)
| Verb / RPC | Server | Gate | Client |
|---|---|---|---|
| `get_requisition(id)` → `row['advert']` | `facade_p3.py:110,116` → `_advert_block` `:244` | — | drawer |
| `_advert_block` returns `{templates[{id,name,family}], suggested_id, versions[...], stale, share_to, can_edit}` | `facade_p3.py:244-276` | `can_edit = _can_recruit(req)` | `hiring_requests_p3.js:215` |
| `jd_from_template {requisition_id, template_id}` | `facade_p3.py:421` | `_require_recruit(req)` | `hiring_requests_p3.js:220` |
| `make_final {jd_id}` | `facade_p3.py:411` (via `_jd` `:405`) | `_require_recruit` | `hiring_requests_p3.js:235` |
| `share_jd {jd_id, employee_id?}` | `facade_p3.py:437` | `_require_recruit` | `hiring_requests_p3.js:225` |
| `copy_jd_link {jd_id}` | `facade_p3.py:451` | `_require_recruit` | `hiring_requests_p3.js:230` |
| `republish {requisition_id}` → `posting.publish_for` | `facade_p3.py:457` | `_require_recruit` | `hiring_requests_p3.js:239` |
| `new_jd {requisition_id, title, body, summary}` | `pb_hiring.py:717` | **no `_require_recruit`**; relies on ORM access and record rules | — |
| `new_jd {…, sections:{role,duties,must,nice,process}}` | `journey.py:751` | `_require_recruit`. Builds HTML from the company story (`pb_hiring_about/building/mission/operate/why`) plus the sections. `role`, `duties` and `must` are required (`:765`) | `hiring_board.js:996-1009` (writingJd) |
| `submit_jd` / `approve_jd` → make_final | `pb_hiring.py:728,732` | — | legacy |
| `open_jd {jd_id}` → form action | `pb_hiring.py:758` | — | `hiring_requests_p3.xml:172` "Edit" |

- **The advert body is edited in the native `pb.hiring.jd` form** (via `open_jd`, menu action `pb_hiring.action_pb_hiring_jd`, `hiring_palette.js:298`). There is no facade verb that saves `body`.

---

## 6. Application form

### 6.1 `pb.hiring.form` (`models/forms_p2.py:243`), `_order = 'is_template desc, sequence, id'`
| Field | Line | Notes |
|---|---|---|
| `name` | `:248` | translate |
| `company_id` | `:249` | required |
| `is_template` | `:251` | True = a template other forms copy from. False = a role's own copy |
| `template_key` | `:256` | set only on the 4 product seeds |
| `origin_template_id` | `:260` | "Copied from" |
| `requisition_id` | `:262` | the role that owns it (`ondelete='set null'`) |
| `language_codes` | `:264` | default `'en_US,vi_VN,id_ID'` |
| `consent_text` | `:267` | translate. `{brand}` and `{months}` are filled in when the page renders |
| `field_ids` | `:270` | One2many to `pb.hiring.form.field`, `copy=False` |
| `active`, `sequence` | `:272-273` | |
| `is_default` | `:274` | "Default for new roles" (meaningful on templates only) |

### 6.2 `pb.hiring.form.field` (`forms_p2.py:658`)
- Fields: `form_id` (`:663`), `sequence`, `kind` (`KIND_SELECTION` `:121`), `key` (`:667`), `label` (translate, required), `help`, `placeholder`, `options` (translate, one per line), `required`, `min_words` / `max_words`, `file_kinds`, `max_mb` (default 5), `portfolio_mode` (`:678`).
- Computed: `locked`, `builtin`, `widget`, `store_to` (`:681-684`, compute `:690`).
- Built-in kinds are in `BUILTINS` (`:73-102`). Six are locked: name, email, phone, country, cv and consent (`LOCKED` `:103`). Each built-in writes into a candidate field, e.g. `email` → `email_from` and `expected_pay` → `salary_expected`.
- Custom kinds are in `CUSTOM_KINDS` (`:110`): short_text, long_text, choice, multi_choice, yes_no, number, date, file, link. Custom keys look like `q_<slug>`.

### 6.3 Templates and how a role gets its form
- Product seeds come from `seeded_templates()` (`:171`): `standard`, `field`, `senior`, `tech` (`:206-209`). `_ensure_templates(companies)` (`:359`) creates them once per company and marks `standard` as `is_default` when no default exists (`:377-387`).
- `_default_template(company)` (`:411`) returns the company's `is_template` and `is_default` form, seeding first if needed.
- **The copy method** is `_pb_clone(vals=None)` (`:320`). It is a hand-written full copy that keeps every language: the raw JSON of translated columns is copied via `_copy_raw` (`:728`). It sets `is_template=False`, `is_default=False` and `origin_template_id`, then copies every field row (`:342-351`).
- **A role gets its form automatically on create.** `pb.hiring.requisition.create` (`forms_p2.py:807`) calls `_pb_ensure_form()` (`:815`), which clones the default template with `{'requisition_id': req.id}` and writes `pb_form_id`.
- `pb_form_id` on the role is at `forms_p2.py:801` ("Application form", `copy=False`). `_pb_fill_forms` (`:828`) backfills on upgrade.
- On the candidate (`hr.applicant`): `pb_form_id`, `pb_form_answers` (Json), `pb_country_id`, `pb_lang`, `pb_consent_on`, `pb_consent_text` (`:841-847`).

### 6.4 Client entry points (forms)
| RPC / verb | Server | Gate |
|---|---|---|
| `get_forms()` | `forms_p2.py:953` | `_can_recruit`. Returns `templates`, `role_forms`, `roles[{id,title,state,form_id,form_name}]`, `languages`, `can_edit=_can_write()` |
| `get_form(form_id, lang)` | `:995` | `_can_recruit` |
| `get_requisition` → `row['app_form'] = {id,name,origin,n_fields,preview_url:'/hiring/preview/<id>'}`, plus `row['form_templates']` **only if `_can_write()`** | `:1433-1448` | |
| `form_copy_to_role {template_id, requisition_id}` | `:1237` | **`_require_write` (Talent lead)**. Archives the old form and clones the new one |
| `form_restore_role {requisition_id, old_id}` | `:1258` | `_require_write` |
| `form_save`, `form_field_save/add/remove/restore`, `form_reorder`, `form_set_default`, `form_new_template`, `form_archive` | `:1064-1299` | all `_require_write` |
- JS callers: `hiring_forms.js:79,96,104,601,615` and `hiring_board.js:2084` (`form_copy_to_role` from the role drawer).

---

## 7. Publishing ("Where it goes")

### 7.1 What publishing a role does
- `requisition.action_publish()` (`requisition.py:895`) calls `pb.hiring.posting.publish_for(id)` (`posting.py:66`).
- `publish_for`:
  1. raises if the role is confidential (`:79`);
  2. opens a role still being set up via `_open_for_candidates()` (`:83-84`, defined `requests_p3.py:437`), which runs `_on_opened` (`requisition.py:678`): country rule, then `_ensure_job`, then the recruiter notice, then referrals;
  3. raises unless `state == 'open'` (`:85`);
  4. calls `_ensure_advert()` if there is no advert in use (`:90`);
  5. calls `_ensure_job()` (`:92`);
  6. writes `website_published=True` and `website_description` on the `hr.job` (`:94-96`);
  7. writes `published=True, advert_stale=False` on the role (`:100`);
  8. creates or refreshes **one `pb.hiring.posting` per `hr.job.platform`** (`:102-118`).

  It returns `{made, refreshed, platforms, mail_on, note, job_id}`.
- `published` is declared at `requisition.py:226` as `fields.Boolean(string='Advertised', copy=False, readonly=True)`.
- `_ensure_job()` (`requisition.py:702`) finds the `hr.job` by (title, company, department) or creates it, and syncs `user_id` (recruiter), `manager_id`, `website_description` and `requirements`.
- Unpublishing: `_close_job()` (`requisition.py:606`) writes `website_published=False`. The verb `p7_unpublish` (`facade_p7.py:229`) also writes `published=False`.
- `hr.job.write` override (`job_boards.py:1216`): taking the job off the careers page calls `_board_request_close()` on listings managed through a board's API.
- Careers-page application gate: `hr.job.pb_hiring_accepts_applications` (`hr_job_ext.py:19`, confidential check added in `requests_p3.py:1566`).

### 7.2 Models
| Model | Def | Key fields |
|---|---|---|
| `pb.hiring.posting` (an advert pack per board) | `posting.py:27` | `requisition_id`, `job_id`, `platform_id` (hr.job.platform), `platform_email`, `subject`, `body_html`, `state` (POSTING_STATES), `sent_on/by`. Unique (requisition, platform) `:53` |
| `pb.hiring.channel` (per company) | `channels_p7.py:114` | `name`, `key`, `kind` (careers/board/social/referral/agency `:44`), `company_id`, `utm_source_id`, `utm_medium_id`, `contact_email`, `platform_id`, `every_country`, `country_ids`, `connector` (`manual`/`email_pack` `:54`), `posting_url_hint`, `active`, `sequence`. Unique (company, key) `:150` |
| catalogue additions to the channel | `board_catalogue.py:24` | `onboarding_stage` (STAGES `:19`), `onboarding_note`, `feed_enabled`, `feed_token`, `linkedin_slots`, `linkedin_source_stage` |
| `pb.hiring.role.channel` (a role on one channel) | `channels_p7.py:256` | `requisition_id`, `channel_id`, `source_id` (**the tracked link**, `hr.recruitment.source`), `state` (not_posted/posted/closed `:57`), `posted_on/by`, `external_url`, `closed_on`, `posting_id`, `sent_on`, `note`. Unique (role, channel) `:281` |
| API listing fields on the role channel | `job_boards.py:413` | `board_reference`, `board_connection_id`, `board_remote_id`, `board_state` (draft/queued/pending/live/closed/attention `:424`), `board_note`, `board_values` (Json) … |
| catalogue feed fields on the role channel | `board_catalogue.py:116` | `feed_selected`, `feed_started`, `feed_expires` |
| `pb.hiring.connection` (per company + provider) | `connections.py:50` | `company_id`, `provider` (`PROVIDERS` `:15`, plus linkedin/seek/vietnamworks added in `job_boards.py:23`), `settings` (Json, system only), `credentials`, `enabled`, `checked_at`, `check_ok`, `check_note` |
| `pb.hiring.board.review` (Transient) | `job_boards.py:798` | the review form for an API listing |
| `pb.hiring.board.event` | `job_boards.py:947` | inbound applications from a board |
| `pb.hiring.referral` | `referral.py:28` | `requisition_id`, `employee_id`, `applicant_id`, `candidate_*`, `state` (read from the candidate) |
| `pb.hiring.agency.submission` | `agency_p7.py:93` | `vendor_id`, `requisition_id`, `applicant_id`, `state` … |
| `agency_vendor_ids` on the role | `requisition_a3.py:36` | Many2many to `pb.vendor` (recruitment agencies) |

- Six channels are seeded per company (`SEED`, `channels_p7.py:65-78`): careers, linkedin, jobstreet (ID only), vietnamworks (VN only), referral, agency. All start with `connector='manual'`. `_ensure_for(company)` (`:171`) is idempotent. The catalogue's `_ensure_for` override (`board_catalogue.py:38`) adds the catalogue boards.
- Board catalogue (static data in `services/board_catalogue.py:23-108`): 28 boards, each with a route of `api` (linkedin, jobstreet only), `partner`, `feed` (careerjet, jooble) or `discovery` (google_jobs). Countries are IN, VN and ID (`:7`).
- `BOARD_PROVIDERS = {"linkedin": "linkedin", "jobstreet": "seek"}` (`services/job_boards.py:9`).
- Which channels a role sees: `_applies_to(req)` (`channels_p7.py:193`) requires the channel to be active, in the same company, and either `every_country` or the role's country (`req.country_id`, else the company's partner country) in `country_ids`.

### 7.3 Tracked links
- `role_channel._ensure_tracker()` (`channels_p7.py:285`) finds or creates an `hr.recruitment.source` on (job, channel utm source) with the website medium and the `hr_recruitment.utm_campaign_job` campaign.
- `_link()` (`:311`): for a referral channel it is `/my/refer?role=<id>`. For tracked kinds (careers/board/social, `:94`) it is `tracker.url`. Agency has no link.
- No job means no link (`facade_p7.py:162-163`).
- Arriving candidates are tagged with `hr.applicant.pb_channel_id` (`channels_p7.py:452`, set in `create` `:457`).

### 7.4 What "ready" / "connected" means, and which RPC reports it
| Channel kind | Meaning of live / ready | Source |
|---|---|---|
| careers | `job_id.website_published` | `facade_p7.py:138,180-182` |
| referral | `referral_open and state=='open'` | `:183-186` |
| agency | at least one `agency_vendor_ids` | `:187-192` |
| board / social | `role_channel.state == 'posted'` (marked by hand or via API). `can_send` = `contact_email and platform_id` | `:174,193-196` |
| API board (linkedin/jobstreet) | `connection._ready()`: `enabled and check_ok` (`connections.py:78-81`), **plus** `_partner_config()` for linkedin/seek (`job_board_platform.py:84-88`) | `job_board_workspace.py:44-55` |
| catalogue status | `'Connected'` / `'Connection setup required'` (api), `'Feed enabled'` / `'Feed setup required'` (feed), `'Careers-page discovery'`, else `'Payobook integration pending'` | `board_catalogue.py:155-162` |

- RPCs:
  - `get_publish_panel(requisition_id)` (`facade_p7.py:131`): `_require_recruit`. Returns `{on_page, confidential, has_job, mail_on, can_setup, can_invite, rows[...], live, apps, agencies_all}`. Rows come from `_p7_row_payload` (`:159`). The API override (`job_boards.py:352`) adds `api_supported`, `api_managed`, `api_status`.
  - `job_board_detail(role_id)` (`job_board_workspace.py:58`, wrapped by `board_catalogue.py:276`): the panel plus `row.connection = {ready, environment, note}`, `delivery_state` and `draft`.
  - `job_board_catalogue()` (`board_catalogue.py:148`): `{boards[{…, enabled, status, ready, onboarding_stage}], countries, can_setup, company}`.
  - `job_board_home()` (`job_board_workspace.py:29`) and `connection_overview()` (`connections.py:164`, needs `_require_write`; extended `job_board_workspace.py:117`).
- Publish-panel verbs (`facade_p7.py`): `p7_publish` (`:223`), `p7_unpublish` (`:229`), `p7_referrals` (`:236`, blocked unless the advert is final, `requisition.py:861`), `p7_mark_posted` (`:250`), `p7_unmark` (`:258`), `p7_close` (`:267`), `p7_send_pack` (`:273`), and `p7_agency_add/remove/invite/unlink` (`:279-316`). Channel set-up verbs (`p7_channel_save/country/add`, `:409-463`) need the Talent lead.
- Other publish entry points: `publish` (`pb_hiring.py:702`, from `hiring_board.js:716,737`), `republish` (`facade_p3.py:457`) and `job_board_save` (`job_board_workspace.py:75`).
- JS: `hiring_p7.js:99` (`get_publish_panel`), `:270` (`p7_publish`); `job_boards.js:22,53,126`.
- `P_PLATFORM_MAIL = 'pb_hiring.platform_mail'` (`hiring_common.py:28`) is the switch for emailing packs to boards (`posting.py:120,192`).

---

## 8. After the offer (settings that apply per role, country or company)

| Setting | Model / field | How it is chosen for a role |
|---|---|---|
| **Offer letter template** | `pb.hiring.offer.letter_template_id` (`offer.py:152`, `pb.letter.template` with `letter_type='offer'` added `offer.py:63-67`) | Set when the offer is created by `_pick_template(req)` (`offer.py:367`, called `:363`). Order: company template **whose NAME contains the country name**, then any company template, then a shared template whose name contains the country name, then any shared template (`:380-389`). Country = `req.country_id or company.country_id`. **There is no field on the role for this.** |
| Country offer setup (cost profile) | `pb.hiring.cost.profile` (`offer_cost.py:13`): `name`, `company_id`, `country_id` (req), `config_id` (hr.formula.config), `gross_input_id`, `employer_rule_ids`, `defaults_json`, `effective_from/to`, **`letter_template_id`** (`:28`), **`company_signer_id`** (`:29`), `active` | Applied by the button `offer.action_country_offer_setup()` (`offer_cost.py:90`). It needs exactly one profile for (company, role country or company country, offer start date in range) (`:93-97`) and then overwrites `letter_template_id` and `pb_company_signer_id`. Fields added to the offer: `pb_cost_profile_id`, `pb_cost_inputs`, `pb_cost_result`, `pb_cost_at` (`:85-88`). `missing_offer_markets()` (`:243`) lists country-rule countries that have no profile in effect. |
| Company signer | `pb.hiring.country.rule.signer_id` (`countries_f2.py:80`) → offer `pb_company_signer_id` (`esign.py:18`) | Set by `offer.create` (`countries_f2.py:227`) through `req._pb_country_signer()` (`:213`), only when the caller did not provide one. A cost profile applied later wins. |
| **Background checks** | `pb.hiring.bgv.template` (`bgv.py:44`): `name`, `sequence`, `required`, `help_text`, `active`, `company_id` (empty = every company) | **By company only**: `lines_for(company)` = company-less lines OR company lines (`bgv.py:68-71`). Copied into `pb.hiring.bgv.item` by `_seed_items` (`:181`) when `open_for(req, applicant)` runs (`:152`, idempotent per (role, candidate)). The offer's create calls `open_for` (`offer.py:344`). No per-country or per-role list. |
| **Documents requested** | `pb.hiring.doc.template` (`docreq.py:44`), same shape as background checks | **By company only**: `lines_for` (`docreq.py:69`). `pb.hiring.docreq.open_for(offer)` (`:163`) creates the request once per offer and seeds items (`:175`). When to ask is one global system setting, `P_DOCREQ_TRIGGER = 'pb_hiring.docreq_trigger'` (`hiring_common.py:55`), with choices `DOCREQ_TRIGGERS` = before_offer / on_check_clear / on_accept (`:200-204`), set by verb `set_docreq_trigger` (`facade_p3.py:579`, Talent lead). |
| Documents the market signs (a hint only) | `COUNTRY_DOC_SETS` constant (`hiring_common.py:465-469`): VN, IN, ID, else `DEFAULT_DOC_SET` (`:470`) | `offer._doc_set()` (`joining_p6.py:977`) by role country. **Hard-coded, cannot be changed in settings.** |
| **Pre-joining list** | `pb.hiring.prejoin.template` (`joining_p6.py:171`): `company_id` (req), `sequence`, `kind`, `title` (`{manager}`/`{name}` placeholders), `owner` (recruiter/manager/candidate…), `due_offset_days`, `active` | **By company only**: `offer._lay_out_prejoin()` (`joining_p6.py:1042`) copies the company's rows into `pb.hiring.prejoin` (`:209`) once per offer. Four defaults (`DEFAULT_PREJOIN` `:61-66`): buddy, laptop, meet-the-team chat, first-day details. Seeded by `_ensure_defaults` (`:188`). |
| Joining tracking | offer fields `expected_join_date`, `joined_on`, `join_status`, `document_ids`, `prejoin_ids`, `buddy_employee_ids`, … (class `HiringOfferJoining` `joining_p6.py:848`, fields `:851-880`); models `pb.hiring.offer.document` (`:129`), `pb.hiring.join.change` (`:780`), `pb.hiring.join.ask` (class `:797`) | per offer |
| **E-sign** | offer fields `pb_sign_connection_id`, `pb_envelope_id`, `pb_sign_status`, `pb_company_signer_id`, `pb_sign_reviewed` … (`esign.py:13-22`) | Provider comes from the **company's** `pb.hiring.connection` (`_for_company(provider, company)`). `esign.action_prepare_esign` (`esign.py:52`) uses `documenso`. **`docusign.py:106` overrides `action_prepare_esign` without calling `super()`** and requires a `docusign` connection (`:116-119`). `docusign` is imported after `esign` (`models/__init__.py:57,60`), so the Documenso path cannot be reached in practice. Recipients: candidate, then company signer as signing order 2 (`esign.py:42-47`). Gate: `_sign_gate` = write access plus `_require_recruit` (`:29-32`). Allowed states: `_pb_esign_states` = hr_ok / sent / accepted (`:24-27`). |
| Candidate data retention | `pb.hiring.retention.rule` (`privacy_p4.py:236`), `_for(company, country)` `:258`, `_months_for` `:267` | per (company, country), with a company default |

**In short:** nothing in "after the offer" is stored on the role. The letter, signer and cost profile are chosen per country, from the role's `country_id` or the company's country. Background checks, documents and the pre-joining list are per company.

---

---

## 9. Budget and sign-off

Doctrine (module docstrings, binding): **sign-offs record and notify; nothing waits for them except the offer**
(`models/requisition_approval.py:4-13`); **over budget tells and never blocks** (`models/requests_p3.py:13-15`, R2);
**the one hard rule: no offer is SENT unless the request is agreed** (RC-D5, `requests_p3.py:16-17`) — and that rule is
switched off when `pb_hiring.signoff_advisory` is on (rize).

### 9.1 Fields

| Field | Who writes it | Line |
|---|---|---|
| `budget_cost` "What it is expected to cost" (annual, `currency_id`) | manager (raise wizard step 4, request page) / native form | `requisition.py:168-172` |
| `currency_id` (required, default company currency) | same | `:165-167` |
| `budget_confirmed` "Confirmed budget" | recruiter/HR via verb `set_budget` | `requests_p3.py:334-338`; verb `facade_p3.py:369-388` |
| `budget_agreement` not_yet/agreed/declined — a tag, blocks nothing | verb `set_budget` | `requests_p3.py:339-342` |
| `budget_status`, `budget_remaining`, `budget_currency_id`, `budget_over_by`, `budget_checked_on`, `budget_note` | system only, `_refresh_budget` (sudo write) | `requisition.py:173-187`, `:414-436` |
| `budget_flag_sig`, `budget_flagged_on` | `_flag_budget` | `requests_p3.py:343-345` |
| Department budget source | `pb.budget.line` rows: `company_id`, `department_id`, `period_month`, `currency_id`, `forecast_cost`, `actual_cost` (module `pb_budget`, manifest dep) | read at `requisition.py:350-379` |
| Company "Told when a request is over budget" | `res.company.pb_budget_flag_user_ids` (M2m res.users) — verb `set_budget_people` (`_require_write`) | `requests_p3.py:268-273`; `facade_p3.py:551-564`; UI `static/src/js/hiring_setup.js:335` |
| Country "Told when over budget" | `pb.hiring.country.rule.budget_user_ids` | `countries_f2.py:74`; `_pb_budget_people` `:116-120` |
| Company "Manpower request approver" (the optional 2nd rung) | `res.company.pb_mr_approver_id` (M2o res.users, internal) — verb `set_mr_approver` (`_require_write`); also on a company form view | `journey.py:196`; `facade_p3.py:566-577`; UI `hiring_setup.js:347`; view `views/journey_views.xml:11` |

No budget field carries field-level `groups` on purpose (line managers write `budget_cost`); money is masked in payloads
instead (RC54–RC56, `RECRUIT_LEDGER.md:342-354`).

### 9.2 How "left in budget" is computed

`_read_budget()` base (`requisition.py:337-395`), as the system with the company clause explicit:
1. No department/company → `unknown` "No part of the business has been named yet."
2. Financial-year window from `pb.budget._current_fy` / `_fy_months` (`_fy_window`, `:323-335`).
3. Rows `pb.budget.line` for (company, department, period in FY). None → `unknown`.
4. Rows in >1 currency → `unknown`. Role currency ≠ rows' currency → `unknown` (**no conversion, ever**, R23/R88).
5. `remaining = Σ forecast_cost − Σ actual_cost`; `budget_cost ≤ remaining` → `within`, else `over` (over = asked − remaining).

Override `requests_p3.py:1108-1135`:
- `budget_cost` ≤ 0 → `unknown` "No expected figure yet…".
- With `budget_confirmed` > 0: expected > confirmed → `over` (note names both); else keeps department `over`, else `within` against confirmed.

Refresh triggers: create (`requisition.py:258-259`); write of `budget_cost/department_id/company_id/currency_id`
(`:453-460`); send-in (`requests_p3.py:884`); verb `refresh_budget` (`pb_hiring.py:657-661`); `set_budget`.

### 9.3 Who is told when over budget — `_flag_budget()` (`requests_p3.py:1183-1234`)

- Runs only when `budget_status == 'over'` and the figures changed since last time (`budget_flag_sig` =
  `cost|confirmed|currency`). Called at send-in (`:893`) and on any later money write while the request is sent
  (`:397-401`).
- People = `_budget_people()` = company list ∪ hiring manager's own manager's login (`:1137-1166`) ∪ the role
  country's `budget_user_ids` (`countries_f2.py:190-195`). Hiring manager = `asked_employee_id` or `requested_by_id`
  (`requests_p3.py:1150-1154`).
- Each gets mail `pb_hiring.mail_template_budget_flag` + a to-do "Over budget: <title>" (each in `_leg`).
- No manager above → timeline note only. No one named → every Head of hiring (`group_hiring_admin`) in the company
  gets a to-do "Name them in Hiring set-up → Who does what" (`:1207-1221`).
- The manager's page sentence: `_page_budget_note()` → `('over'|'within'|'unknown', sentence)` (`:1236-1263`).

### 9.4 The route (who signs off, in what order)

`register_chain('pb.hiring.requisition', 'hiring_request', submit_state='sent_in', driven=('hr_ok','agreed'),
draft_state='writing', refuse_state='not_approved', reverse_to=('writing',), employee_field='requested_by_id',
amount_field='budget_cost', currency_field='currency_id', date_field='target_start_date',
state_field='request_state')` — `requisition_approval.py:37-49`. The route drives `request_state`, never `state`.

Default route (`hiring_steps()`, `:53-64`), seeded per company by `_approval_seed_default` (`:147-161`, fills role
`hr_lead` from `group_hiring_manager`):
1. `role_step('Head of HR', 'hr_lead', key='hr')` — the holders of the `hr_lead` approval role for the company.
2. `manager_step("The company's named approver", key='mgr', condition={'fact':'named_approver','op':'eq','value':True})`
   — only when `res.company.pb_mr_approver_id` is set; `_approval_manager_uids()` returns that user
   (`journey.py:557-560`).

- The manager's own "Send in" IS the manager's agreement (no manager rung).
- Finance is NOT on the route. Over budget never adds a rung.
- Route facts available to a published route: `over_budget`, `budget_known`, `headcount`, `budget_cost`, `role_type`,
  `department`, `named_approver` (`requisition_approval.py:76-113`). A company can publish a different route
  (approval matrix); a department can be given its own (binding note `:153-158`).
- Revision stamp (what an approver agreed to; change → approval is for a different request): title, department,
  headcount, amount, currency (`:115-123`) + `pb_role_level`, `pb_assignment`, `reporting_manager_id`,
  `pb_target_close_date` (`journey.py:562-569`). Budget STATUS deliberately not in the stamp.
- No route published (dormant ladder): `_approval_transitions` — anyone allowed by `_may_send_in` sends in; agree /
  not approved = `GROUP_MANAGER` (`requisition.py:106-115`, `:502-510`; `requests_p3.py:1017-1049`).
- `_chain_engine_write` runs as the system (approvers may hold no hiring group) (`requisition.py:620-645`;
  `requests_p3.py:413-416`).
- Live data: payobook company 5 and rize bind the hiring request to "No approval needed" → send-in = agreed at once
  (RC45, `RECRUIT_LEDGER.md:297-302`).
- Who to name in sentences: `_agree_holders_names()` = open seats now, else every `hr_lead` responsibility member,
  else "the Head of HR" (`requests_p3.py:1268-1294`).

### 9.5 `signoff_advisory` and `_offer_block_reason`

- Switch `pb_hiring.signoff_advisory` (`P_SIGNOFF_ADVISORY`, `hiring_common.py:76`), default `'0'` (`:83`), ON for rize
  (`RFIT_LEDGER.md:49-58`). Read via `advisory(env)` (`hiring_common.py:569-572`). Talent lead toggles it in set-up
  `SWITCHES` (`board_p1.py:60-69`, verb `set_switch` `:1196-1203`); exposed to the board (`board_p1.py:672,1098`).
- `_offer_block_reason()` (`requests_p3.py:1296-1319`): `''` when `request_state=='agreed'`; otherwise one sentence
  per state (sent_in/hr_ok → "Ask <names> to press Agree"; asked/writing with asked manager → "still with <name>";
  writing → "has not been sent in"; not_approved → "was not approved"; none → "no agreed hiring request"). The
  sentences point at "the role's Details tab" — **they must be re-worded when Details is retired**.
- Advisory override returns `''` always (`signoff_advisory.py:438-441`) and adds `offer_signoff_note` to
  `_request_facts` (`:443-457`). Offers then send from draft and record `signoff_state` on the offer
  (`signoff_advisory.py:68-430`).
- Consumers of the block reason: `_request_facts()['offer_block_reason'|'can_send_offer']` (`requests_p3.py:1379-1380`)
  and the offer send path (offer side, NOT re-read here).

### 9.6 Send-in checklist (what must be on the role before "Send in")

`_request_checklist()` (`requests_p3.py:698-739`), keys in order: `role` (title, department, **country**), `why`
(role_type), `headcount` ≥1, `city` (location), `reports_to` (reporting_manager_id), `level` (optional),
`needs` (requirements or `pb_jd_file`), `budget` (>0), `close_by` (`pb_target_close_date`), `rounds` (≥1
`step_ids`). The manager's page counts from the same list (`_page_questions`, `:741-744`). A studio's "Check and open"
can reuse it verbatim.

---

## 10. Who recruits for where

### 10.1 The per-country table: `pb.hiring.country.rule` (`country_rule.py:27`)
| Field | Def | Meaning |
|---|---|---|
| `company_id` | `country_rule.py:32` | required |
| `country_id` | `:35` | **empty = fallback for every other country in the company** |
| `recruiter_id` | `:39` | required |
| `recruiter_manager_id` | `:43` | legacy "recruiter's manager" |
| `active`, `note` | `:48-49` | |
| `ta_lead_id` | `cover_routing.py:8` | Talent lead for the country |
| `cover_hr_fallback_id`, `ta_absent_from/until` | `cover_routing.py:9-11` | stand-in while the lead is away |
| `budget_user_ids` | `countries_f2.py:74` | told when a request is over budget |
| `signer_id` | `countries_f2.py:80` | signs offers for the company |
| `stage_preset_id` | `countries_f2.py:85` | the stage set a new role starts with |
| `tz` | `countries_f2.py:89` | office time zone (auto-filled on create `:95`) |

- Constraints: unique (company, country) (`country_rule.py:51`), and at most one active fallback per company (`:56`).
- Lookup: `rule_for(company, country=None)` (`country_rule.py:81`) tries the exact country first, then the company fallback, and never another company.
- On the role: `_pb_country_rule()` (`countries_f2.py:181`) calls `rule_for(company, req.country_id or company.country_id)`.
- Readiness: `_readiness()` (`countries_f2.py:122`) checks recruiter, lead, stand-in, budget people and signer (`PEOPLE_KEYS` `:46`), plus retention months and stage set. `_pb_status()` (`:164`) returns ready / almost / todo.
- Setup screen: `get_countries()` (`facade_f2.py:195`, `_can_recruit` to read, `can_edit=_can_write`). Verbs `country_add/save/remove/restore/people` (`facade_f2.py:273-427`). Field map `PERSON_FIELDS` (`facade_f2.py:46-51`): recruiter → `recruiter_id`, lead → `ta_lead_id`, standin → `cover_hr_fallback_id`, signer → `signer_id`.

### 10.2 Defaults on a new role
| Who | How it is resolved | file:line |
|---|---|---|
| **Recruiter** | `create` (`requests_p3.py:378`) calls `_assign_recruiter(tell=True)` (`:421`) when no recruiter was given. That calls `_apply_country_rule()` (`requisition.py:767`), which writes `recruiter_id` (only if empty) and `recruiter_manager_id` from the rule. It runs again at send-in (`_hand_to_country_team` `requests_p3.py:922`, called `:892`) and on open (`_on_opened` `requisition.py:696`). The Open-a-role sheet may pass `recruiter_id` (`facade_p3.py:296`), and the JS defaults it to the current user if they are a recruiter (`hiring_requests_p3.js:29`). The recruiter list comes from `journey_options()['recruiters']` = members of `group_hiring_user` in the user's companies (`facade_p3.py:466-479`). | |
| Talent lead (told, not stored on the role) | `rule.ta_lead_id`, else `rule.recruiter_manager_id` (`requests_p3.py:969-972`). Mail: `_notify_recruiters` (`requisition.py:793`, pairs `:804-811`). Company-wide leads: `_talent_leads()` (`requests_p3.py:667`) = active internal members of `group_hiring_manager` in the role's company. | |
| **Hiring manager** | No dedicated field. `requested_by_id` (`requisition.py:144`, "Asked for by") is set to the creator's employee by `new_role` (`facade_p3.py:297-300`) and by `_ask` (`requests_p3.py:600`). `asked_employee_id` is set by `_ask`. `reporting_manager_id` (`requisition.py:149`) is set from the payload in `journey._act_create` (`journey.py:724-728`). `_pb_manager_targets()` (`privacy_p4.py:310`) treats requested_by and asked as "Hiring manager" and reporting_manager as "Reporting manager". | |
| **Interviewers** | **No default resolution exists.** Interview rounds are `pb.hiring.step` rows (`requisition.py:51`) with `owner_id` "Who runs it" (`:62`), created only from the Raise-a-request payload `interviews[{owner_id, focus}]` (`journey.py:739-748`), from `request_steps` (`facade_f2.py:590`) or by hand. The stage preset (`board_p1.py:76`, matched by `_match(company, dept, country)` `:123`, country override `countries_f2.py:205`) only sets the visible columns `pb_visible_stage_ids` (`board_p1.py:150-166`), not people. Panel people per interview: `pb.hiring.interview.panel_employee_ids`; `_pb_panel_targets` (`privacy_p4.py:330`). | |
| Stage set | `_pb_default_stage_ids()`: country rule's `stage_preset_id` (`countries_f2.py:205`), else preset matched by department + country, then department, then country, then Standard (`board_p1.py:168`) | |

---

## 11. Security

### 11.1 Groups (`security/pb_hiring_security.xml`)
| xml id | Display name | Implies | Line |
|---|---|---|---|
| `pb_hiring.group_hiring_user` | Recruiter | `base.group_user`, `hr_recruitment.group_hr_recruitment_user` | `:40-46` |
| `pb_hiring.group_hiring_manager` | Talent lead | `group_hiring_user`, `hr_recruitment.group_hr_recruitment_manager` | `:48-57` |
| `pb_hiring.group_hiring_admin` | Head of hiring | `group_hiring_manager`. Members: `base.user_root`, `base.user_admin` | `:59-68` |
| `pb_hiring.group_hiring_only` | Hiring only | (none; limits navigation) | `:70` |

- The privilege `res_groups_privilege_hiring` (`:34`) sits in category `module_category_hiring` (`:27`).
- Rule `rule_hiring_only_role_directory` (`:74`) hides `biz_access` role profiles from Hiring-only users.
- External group used by the agency verbs: `pb_vendor_access.group_vendor_manager` (`facade_p7.py:30`).

### 11.2 Record rules on `pb.hiring.requisition`
| xml id | Line | Groups | Domain |
|---|---|---|---|
| `rule_requisition_company` | `:87` | global | `['|', ('company_id','=',False), ('company_id','in',company_ids)]` |
| `rule_requisition_own` | `:238` | `base.group_user` | requested_by_user_id = me OR reporting_manager_id.user_id = me OR recruiter_id = me OR asked_user_id = me OR (department_id.manager_id.user_id = me AND **not is_confidential**) |
| `rule_requisition_all` | `:250` | `group_hiring_user` | `[(1,'=',1)]`. **Every recruiter sees every role, confidential ones included** |
| `rule_requisition_seat` | `:420` | `base.group_user` | `[('seat_user_ids','in',user.id)]` (people who hold an approval seat) |

- These rules sit inside `<data noupdate="1">` (`:80-407`), so an upgrade does not refresh them.
- Matching rules for job descriptions: `rule_jd_company` `:93`, `rule_jd_own` `:257` (requested_by / reporting manager / recruiter; **no confidential clause**), `rule_jd_all` `:264`, `rule_jd_seat` `:431`.
- Company-only rules (in `noupdate` `:465-488`): `rule_stage_preset_company` `:466`, `rule_jd_template_company` `:472`, `rule_jd_comment_company` `:477`, `rule_hiring_form_company` `:483`.
- Other files: `rule_channel_company` and `rule_role_channel_company` (`recruit_p7_security.xml`); connection, visibility_policy and cost_profile company rules (`connections_security.xml`, which use `('company_id','in',company_ids)` with no False branch).

### 11.3 ir.model.access (`security/ir.model.access.csv`), columns R W C D
| Model | base.group_user | Recruiter | Talent lead | Head of hiring | system | Lines |
|---|---|---|---|---|---|---|
| requisition | 1110 | 1110 | 1110 | 1111 | 1111 | 2-6 |
| step | 1111 | 1111 | 1111 | — | 1111 | 7-10 |
| jd | 1110 | 1110 | 1110 | 1111 | 1111 | 11-15 |
| jd.template | — | 1000 | 1111 | (inherits) | 1111 | 112-114 |
| jd.comment | — | 1010 | — | 1111 | 1111 | 115-117 |
| form / form.field | — | 1000 | 1111 | (inherits) | 1111 | 106-111 |
| stage.preset | 1000 | — | 1111 | — | 1111 | 102-104 |
| posting | 1000 | 1110 | 1110 | 1111 | 1111 | 21-25 |
| country.rule | 1000 | 1000 | 1111 | 1111 | 1111 | 26-30 |
| channel | 1000 | 1000 | 1110 | 1111 | 1111 | 155-159 |
| role.channel | — | 1110 | 1111 | 1111 | 1111 | 160-163 |
| connection | — | 1000 | — | — | 1111 | 177-178 |
| visibility.policy | — | 1000 | 1111 | — | — | 179-180 |
| cost.profile | — | 1000 | — | — | **1111 (system only)** | 181-182 |
| bgv.template / doc.template | 1000 | 1000 | 1000 | 1111 | 1111 | 56-60 / 69-73 |
| prejoin.template | — | 1111 | 1111 | 1111 | 1111 | 139-142 |

- Role creation is wider than the access list suggests: `requisition.create` calls `_require_raise()` for anyone not running as sudo (`requisition.py:250-251`).

### 11.4 Access helpers used by the facades
| Helper | Def | What it checks |
|---|---|---|
| `_can_read()` | `pb_hiring.py:79`; extended `pb_hiring_a3.py:45` | in any hiring group, OR `_can_raise`, OR covering someone |
| `_can_write()` | `pb_hiring.py:94` | Talent lead or Head of hiring |
| `_can_admin()` | `pb_hiring.py:99` | Head of hiring |
| `_can_recruit(requisition=None)` | `pb_hiring.py:103`; extended `pb_hiring_a3.py:59` | in any hiring group; or a cover (with a role: that role's `recruiter_id` is someone they cover; without a role: any active cover) |
| `_require_recruit(requisition=None)` | `pb_hiring.py:125`; extended `pb_hiring_a3.py:79` | raises unless in a hiring group, or a cover that names a covered role. **For group members it ignores which role is named** (confidential included) |
| `_require_write()` | `pb_hiring.py:134` | raises unless `_can_write` |
| `_cover_scope()` | `pb_hiring_a3.py:103` | recruiter uids the caller covers (`[]` for group members) |
| `_covered_uids()` | `pb_hiring_a3.py:41` | from `pb.hiring.cover.covered_recruiter_uids()` |
| `_role_readable(req)` | `board_p1.py:234` | `check_access('read')` on the role as the user |
| `_can_move(req)` / `_require_move` | `board_p1.py:214/227` | recruiter or cover; a line manager only when the switch is on and the role is readable |
| `_is_hiring_reader(req=None)` | `facade_p4.py:53` | hiring group, or cover of this role |
| `_is_hiring_user(user)` (module function) | `privacy_p4.py:107` | user in any hiring group |
| `requisition._can_raise(user)` / `_require_raise()` | `requisition.py:466/494` | hiring group OR department manager (via `hr.department.manager_id`) in the current companies |
| `_p7_role` / `_p7_row` / `_p7_can_invite` / `_p7_require_invite` | `facade_p7.py:40/49/58/63` | role or role-channel exists plus `_require_recruit`; invite = `_can_write` or vendor manager |
| `_workspace_role(role_id)` | `job_board_workspace.py:19` | `_p7_role`, the role's company is the current company, and (covered recruiter or `_role_readable`) |
| `_catalogue_channel(key)` | `board_catalogue.py:138` | `_can_recruit` and the key is in the catalogue |
| `_pb_form(form_id)` | `forms_p2.py:987` | the form exists and its company is in the user's `company_ids` |
| `_sign_gate()` (offer) | `esign.py:29` | write access plus `_require_recruit(req)` |
- A grep for `def _pb_check` / `_pb_is_` found only `forms_p2._pb_check` (`:433`, which validates an application) and unrelated helpers (`interview_lock.py:67`, `staff_mail_f3.py:467`). Neither is an access gate.

### 11.5 Confidential roles: `visibility_policy.py` and `privacy_p4.py`
- `is_confidential` is on the role (`requests_p3.py:347`). Setting it calls `_apply_confidential()` (`requests_p3.py:513`, triggered from `write` `:402-405`), which closes referrals, sets `published=False` and runs `_close_job()`. Verb `set_confidential` (`facade_p3.py:390`) needs `_require_recruit`.
- What a confidential role is blocked from:
  - publishing (`posting.py:79`);
  - board saves (`job_board_workspace.py:80`, `job_boards.py:486`);
  - the careers job list (`requests_p3.py:1545`) and accepting applications (`:1566-1570`);
  - referrals (`requests_p3.py:1557`, `requisition.py:865,882`);
  - feeds (`board_catalogue.py:88,311`).
- Who can see a confidential role: the only rule that narrows it is the department-manager clause in `rule_requisition_own`. All recruiters, through `rule_requisition_all`, plus the asker, the reporting manager and the role's recruiter still see it.
- `visibility_policy.py` (`pb.hiring.visibility.policy`, `:8`) controls **which parts of a candidate** (profile, cv, portfolio, answers, scorecards, expected_pay …) a hiring manager, panel member or named group may see at each stage (`_parts_for` `:59`). It does **not** affect whether a role is visible. Defaults are recommended per country (`countries_f2.py:268-320`).
- `privacy_p4.py` adds candidate shares (`pb.hiring.share` `:116`), recruiter notes (`:204`), retention rules (`:236`) and the people lists `_pb_manager_targets` (`:310`) and `_pb_panel_targets` (`:330`). It **does not change role visibility**.

---

### 11.6 Gaps and oddities found in sections 5–11 (verified)
1. `_act_new_jd` without `sections` (`pb_hiring.py:717`) has no `_require_recruit`. It relies on the access list plus `rule_jd_own`, so a manager who asked for the role can create an advert version through the RPC.
2. `_act_jd_from_template` (`facade_p3.py:424`) reads the template with sudo and never checks that it belongs to the role's company.
3. A recruiter cannot change a role's application form. `form_copy_to_role` and the editor verbs need the Talent lead (`_require_write`), and the `form_templates` list is only sent to `_can_write` users (`forms_p2.py:1443`).
4. The offer letter is matched to a country by a substring of the template **name** (`offer.py:381-385`), not by a country field.
5. `docusign.action_prepare_esign` (`docusign.py:106`) does not call `super()`, so the Documenso path in `esign.py:52` cannot be reached.
6. Background checks, document requests and the pre-joining list are per company only. The documents a market signs come from a hard-coded constant. The cost profile can only be edited by system administrators (access line 182).

---

## 12. The shared guided shell (`pb_guided_studio`) and its consumers

Paths are repo-relative unless the table names the module.

### 12.A. `pb_guided_studio` — full public API

#### A.0 Module facts

| Item | Fact | Ref |
|---|---|---|
| Manifest version | `19.0.1.9.3` | `pb_guided_studio/__manifest__.py:4` |
| Name / summary (user-visible, no vendor word) | "Payobook guided set-up shell" / "Step-by-step set-up with a live summary and worked examples" | `__manifest__.py:2-3` |
| Depends | `web`, `pb_import_kit`, `pb_hub` | `__manifest__.py:6` |
| Assets (`web.assets_backend`, in order) | `scss/guided_studio.scss`, `js/icons.js`, `js/parts.js`, `js/list_editor.js`, `js/guided_studio.js`, `xml/guided_studio.xml` | `__manifest__.py:8-15` |
| Python models / data | none (`__init__.py` empty; no `data`) | `pb_guided_studio/__init__.py` (0 lines) |
| i18n | `i18n/pb_guided_studio.pot`, `vi_VN.po`, `id_ID.po` (226 lines each, 38 msgids in the pot) | `pb_guided_studio/i18n/` |
| Import paths | `@pb_guided_studio/js/guided_studio`, `@pb_guided_studio/js/parts`, `@pb_guided_studio/js/list_editor`, `@pb_guided_studio/js/icons` | e.g. `pb_leave_setup/static/src/js/policy_studio.js:7-9` |
| `pb_hiring` already depends on it | yes | `pb_hiring/__manifest__.py:200` |

#### A.1 `useGuidedStudio(options)` — `static/src/js/guided_studio.js:31-204`

Must be called in the `setup()` of the **client-action component itself**: it reads `useComponent().props.action` (URL step, `firstStep`, `:20-29`) and calls `owner.props.updateActionState?.({step})` (`:79`).

**Options (all optional except `steps`, `status`)**

| Option | Type | Effect | Ref |
|---|---|---|---|
| `steps` | `Step[]` (A.3) | the rail | `:34` |
| `status` | `(key) => {state, text}` | rail dot + status line; `count` = number with `state === "done"` | `:46, :53` |
| `initialStep` | key or `() => key` | opening step (wins over URL `?step=`, which is honoured only when the URL's action equals this action — D5) | `:18-29` |
| `locked` | `(key) => bool` | step button disabled, `go()` refused, `lockHint` as title | `:54-58`; xml `:30-31` |
| `canGo` | `(key) => bool` | `false` = locked (same as `locked`) | `:54` |
| `onLeaveStep` | `async (fromKey) => bool?` | awaited before every move; returning `false` cancels the move. **This is where a consumer saves.** | `:67` |
| `onSelect` | `(key, from) => void` | called on every move (and when the current step is chosen again: `(key,key)`), same tick | `:62, :78` |
| `markSeenOnEnter` | bool | marks the arrived-at step seen too | `:69` |
| `nextKey` / `backKey` | `() => key` | override Next / Back target (folded rails) | `:85-86` |
| `primary` | `() => any` | Ctrl/Cmd+Enter and the footer primary button; default `next()` | `:88`; xml `:50` |
| `backXmlid` | xmlid string | `exit()` → `goBack(action, {xmlid})` from `pb_hub` (breadcrumb first, then the xmlid) | `:89`; `pb_hub/static/src/js/hub_nav.js:182-190` |
| `scroll` | `"smooth"` | smooth scroll to top on step change (respects reduced motion) | `:143-144` |
| `beforeLeave` | `(...args) => bool \| Promise<bool>` | `useSetupAction({beforeLeave})` — leaving the action (breadcrumb, menu); default `true` (D2) | `:161` |
| `dirty` | `() => bool` | only used for the browser `beforeunload` prompt | `:162-164` |
| `inactive` | `() => bool` | window keys ignored while true (loading, own dialog, done card) | `:168` |
| `capture` | bool | keydown listener in capture phase; Esc on the shell dialog `stopPropagation` | `:176, :197` |
| `arrowsMove` | bool | Alt+↓ = `next()` instead of `primary()` | `:189-192` |

**Returned `studio` object** (`:45-135`)

| Member | Meaning | Ref |
|---|---|---|
| `steps`, `status` | as passed | `:46` |
| `state` (reactive `useState`) | `{step, seen:{}, saved:"saved", moving:false, toast:null, dialog:null, turn:0}` | `:35-36` |
| `rootEl` | shell root element once mounted, else null | `:48` |
| `_attach(ref)` / `_detach(ref)` | called by `GuidedStudio.setup` | `:49-50`, `:219-224` |
| `current` / `index` / `count` | current step object / its index / number of `done` steps | `:51-53` |
| `locked(key)` / `canGo(key)` | see options | `:54-55` |
| `go(key, {focus})` | async; refuses unknown/locked/while `moving`; runs `onLeaveStep`; marks old step seen; `select()` | `:56-72` |
| `select(key, {focus})` | move WITHOUT `onLeaveStep` (used after load / after a refusal); sets URL step; focuses `#focus` id or `main h1` after patch (S123) | `:74-82`, `:136-153` |
| `next()` / `back()` / `skipToEnd()` / `primary()` / `exit()` | navigation | `:85-89` |
| `ask(key, method, args, apply)` | latest-reply-wins RPC; drops replies after destroy. **Does not catch** — the caller wraps try/catch | `:90-95` |
| `later(key, ms, fn)` | per-key debounce (cleared on destroy) | `:96-99`, `:198-202` |
| `toast(msg, {kind:"ok"\|"error"\|"info", action:{label, run, icon?}, ms})` | 7 s default (`TOAST_MS`) | `:10, :100-106` |
| `closeToast()` / `toastAction()` | | `:107-115` |
| `confirm(title, line, okLabel)` or `confirm({title, line, ok, cancel, safe:"ok"\|"cancel", scrimCancels, align:"end"})` → `Promise<bool>` | in-page alertdialog; focus trap Tab; Esc = cancel; focus returns to opener | `:116-134`, `:154-160`, `:173-186` |
| `closeDialog(ok)` | | `:129-134` |

**Keyboard** (`:167-197`): only when the event target is inside the shell root (or body/html) — D3. Dialog open: Esc closes (false), Tab trapped. Else `Alt+↓` → primary (or `next` with `arrowsMove`; not on last step), `Alt+↑` → back, `Ctrl/Cmd+Enter` → primary. `ev.repeat` ignored.

#### A.2 `GuidedStudio` component — `guided_studio.js:206-294`, template `pb_guided_studio.Studio` (`xml/guided_studio.xml:3-74`)

**Props** (array form, all optional except `studio`; `:208-217`)

| Prop | Type | Default behaviour | Ref |
|---|---|---|---|
| `studio` | object from `useGuidedStudio` | required | `:208` |
| `crumbs` | string[] | last one bold; path parts hidden < 760px | xml `:9`; scss `:456` |
| `backLabel` | string | text of the built-in outline Back button (calls `s.exit()`) | xml `:7` |
| `chip` | `{tone, label}` | `pbgs-chip is-<tone>`; styled tones `ok`, `primary`, `warn` | xml `:10`; scss `:279-281` |
| `readonly` | bool | hides Saved / progress / Skip; h1 = step `title`, lead dropped; footer button outline "Next" | xml `:12, :42, :49-50` |
| `readonlyAction` | `{label, icon, onClick}` | ONE primary button at right of top bar (rendered whenever given) | xml `:18` |
| `loading` | bool | skeleton (slot `skeleton` or 3 grey blocks) | xml `:20` |
| `state` | bool | renders slot `state` instead of the 3 columns (error / denied / empty) | xml `:21` |
| `nextDisabled` | bool | disables the built-in primary | xml `:50` |
| `rootClass` | string | extra class on root (screen prefix, `pbgs--wide`) | js `:241-244` |
| `header` | `false` | hides eyebrow + h1 + lead (screen draws its own) | xml `:42` |
| `showSaved` | `false` | hides the Saved indicator | xml `:13` |
| `skip` | `{show, disabled, title}` | default: hidden on last step, disabled while last step locked | js `:278-287` |
| `kbdHint` | bool | "Ctrl Enter" hint beside primary | xml `:47` |
| `backTitles` | bool | Back button shows previous step's title | xml `:46` |
| `groups` | `{required, optional, finish}` | rail headings; default "Required" / "Optional, with defaults" / "Finish" | js `:227-230` |
| `railLabel` | string | `nav` aria-label, default "Steps" | js `:245` |
| `asideLabel` | string | `aside` aria-label (use `asideLabel.translate="…"` for a literal) | xml `:54`; `pb_new_hire/static/src/xml/new_hire_studio.xml:16` |
| `railCoach` / `asideCoach` | string | `data-coach` hooks for tours/coach | xml `:23, :54` |
| `asideClass` | string | e.g. `'pbgs-side--one'` (one card keeps full width at 760–1179px) | scss `:450` |
| `footer` | `false` | hides Back / primary row | xml `:45` |
| `toastClose` | `{size, title}` | toast close icon size (16) / "Close" tooltip | js `:290-292` |
| `progressClass` | string | class on progress text | xml `:14` |
| `top` | `false` | no top bar (`pbgs--notop`) | xml `:5`; js `:242` |
| `progress` | `false` | hides meter | xml `:14` |
| `eyebrow` | string | overrides "Step n of m · Group" | js `:269-274` |
| `filter` | `(step) => bool` | rail shows only kept steps (index mode) | js `:232-235` |
| `dotIcons` | bool | dot = `step.icon` | xml `:32` |
| `index` | bool | `pbgs--index` (Settings index mode; rail scrolls) | js `:242`; scss `:340-348` |
| `meter` | `{now, max, label}` | replaces "N of M steps done" | js `:247-254` |
| `fold` | `{group, open, label, toggle}` | Show more / Fold away for a group | js `:213-216, :255-268` |

**Slots**: `back`, `crumb`, `top-extra`, `skeleton`, `state`, `rail-top`, `rail-empty`, `default` (step body), `primary` (replaces footer primary; also makes it show on the last step, js `:288`), `footer-extra`, `facts` (side card 1), `example` (side card 2), `overlay` (own dialogs). Refs: xml `:6, 8, 17, 20, 21, 24, 38, 43, 48, 51, 54, 56`.

**Fixed text it draws (translated via the shell's catalogue):** "Skip to the end", "Back", "Next", "Save and continue", "Cancel", "Saved"/"Saving…"/"Not saved — retrying"/"Not saved yet" (js `:275-277`), "%(done)s of %(total)s steps done" (js `:248`), "Step %(n)s of %(m)s · %(group)s" (js `:273`).

**Footer rule**: built-in primary only when NOT on the last step (xml `:49`); its label is `step.next` if given, else "Save and continue" ("Next" in readonly). On the last step the screen puts its own final button in the step body (LP: `policy_studio.xml:113`; NH: `StepCheck`) or in slot `primary`.

#### A.3 Step definition shape (keys read by the shell)

| Key | Used for | Ref |
|---|---|---|
| `key` (string, unique) | identity, URL `step` | js `:23-28` |
| `title` | rail title; h1 in readonly | xml `:34, :42` |
| `heading` | h1 (question) | xml `:42` |
| `lead` | one lead line | xml `:42` |
| `group` | `"required" \| "optional" \| "finish"` (or any key of `groups`) → rail heading + eyebrow | js `:236-238, :272` |
| `next` | primary button label | xml `:50` |
| `n` | number in the dot (else position) | js `:240` |
| `lockHint` | tooltip of a locked step | xml `:31` |
| `icon` | dot icon when `dotIcons` | xml `:32` |

#### A.4 Status / progress / checklist contract

- `status(key)` → `{state, text}`; `state ∈ "done" | "todo" | "warn" | "soon"` (+ anything → `is-<state>` class). Dot: current step always shows its number on indigo (SHELLMOVE P3; xml `:33`, scss `:110-114`, test_27); `warn` → triangle; `done` → tick. Text colours scss `:117-120`.
- Progress meter = `count / steps.length` (js `:248-254`), `role="progressbar"` (xml `:14`).
- Seen steps: `studio.state.seen[key]` set when leaving (js `:68`); consumers use it for "todo until visited" (LP `policy_studio.js:327-328`).
- Checklist part: `GsChecklist` rows `{kind:"ok"|"warn"|"bad", title, line?, jump?, step?}`; `onJump(row.step)` (xml `:89-92`; parts.js `:23-27`).

#### A.5 Save / autosave / dirty / read-only

| Topic | As built | Ref |
|---|---|---|
| Who saves | **The consumer.** The shell never calls the server. It awaits `onLeaveStep` before a move and shows `studio.state.saved`, which the consumer sets (`"saved"\|"saving"\|"failed"\|"unsaved"`). Initial value is `"saved"` — a brand-new record must set `"unsaved"` itself. | js `:35, :67`; xml `:13`; LP sets it `policy_studio.js:114, 214, 223, 251, 283` |
| Dirty | `dirty()` only feeds `beforeunload`; leave-the-action guard is `beforeLeave` | js `:161-164` |
| Read-only | `readonly` prop (A.2); inputs are the consumer's to disable | xml `:12, :42, :49` |
| URL | `updateActionState({step})` on every `select` | js `:79` |

#### A.6 Parts — `static/src/js/parts.js` (templates in `xml/guided_studio.xml`)

| Export | Props (`?` optional) | Notes | Ref |
|---|---|---|---|
| `GsChoiceTiles` | `options:[{value,title,line}]`, `value`, `onChange(value)`, `usual?` (value tagged "Usual choice"), `disabled?` | real buttons, `aria-pressed` | parts `:8-11`; xml `:75-80` |
| `GsSwitchRow` | `label`, `value`, `onChange(bool)`, `line?`, `disabled?`, `saved?` | `role="switch"` | `:14-18`; xml `:81-86` |
| `GsBigNumber` | `label`, `value`, `suffix`, `onChange(rawString)`, `disabled?`, `step?` (0.5), `error?` | fires on every input with the **string**; uses `type="number"` | `:19-22`; xml `:87-88` |
| `GsChecklist` | `rows`, `onJump?` | see A.4 | `:23-27`; xml `:89-92` |
| `GsExample` | `title`, `busy?`, `failed?`, `onRetry?`; slots `inputs`, `default` | dark "Try it" card, `aria-live="polite"`, dims when busy/failed, "Could not refresh · Retry" | `:28-32`; xml `:93-97` |
| `GsYearStrip` | `months`: 12 × `[left,width]` (0..1) or `"q"` (hatched "decided by a person") | | `:33-39`; xml `:98` |
| `GsSplitBar` | `parts:[{value, tone}]` (`tone:"over"` pink) | | `:40-47`; xml `:99`; scss `:328` |
| `GsDone` | `title`, `line`, `backLabel`, `onBack`, `openLabel?`, `onOpen?` | done card; must be wrapped by the consumer in `.pbim.pbgs > .pbgs-work.pbgs-work--one` (it is outside the shell) | `:48-53`; xml `:100`; LP `policy_studio.xml:19` |
| `GsRing` | `value`, `max`, `label?`, `size?` (32) | small progress ring | `:56-62`; xml `:101` |
| `GsField` | `label`, `onCommit(value[, file])` (return `false` to revert), `value?`, `type?` (`text`\|`number`\|`date`\|`select`\|`color`\|`secret`\|`image`), `line?`, `options?:[{value,label}]`, `placeholder?`, `saved?`, `error?`, `disabled?`, `suffix?`, `isSet?`, `preview?`, `accept?`, `min?`, `max?`, `step?`, `busy?`, `readonly?` | commits once per change (blur/Enter/pick); number = text box + strict `gsParseNumber`; refuses below `min` (default 0) in words | `:69-150`; xml `:103-143` |
| `GsRowPanel` | `title`, `onClose`, `line?`, `eyebrow?`, `onSave?`, `saving?`, `canSave?`, `wide?`; slots `default`, `footer` | side panel / drawer < 1240px / sheet < 700px; host wraps in `.pbgs-rp-wrap.is-open` | `:157-180`; xml `:193-201`; scss `:420-445` |

`list_editor.js`: `GsListEditor` props `label, columns, rows, onSave, onAdd?, addLabel?, total?, onMore?, readonly?, empty?, onRemove?, removeAsk?, removeLabel?, confirm?, isOff?, rowKey?, onOpen?, openLabel?, openRow?` (`:58-60`); column spec `{key,label,type:text|number|date|select|switch|static, options?, readonly?(row), ask?(row,value), show?(row), placeholder?, min?, suffix?, width?, optional?}` (`:10-16`); `onSave(row,key,value) → true|false|"message"` (`:21`); exports `GS_LIST_PAGE = 50` (`:39`), `gsParseNumber(raw)` (`:47-51`, "" → 0, else NaN on any typo).

`icons.js`: `gsIcon(name, size=16)` caches `ic()` of `pb_import_kit` (one `markup()` per name+size; LP12) (`icons.js:6-12`). Names must exist in `pb_import_kit/static/src/js/import_icons.js` (test_22).

#### A.7 SCSS — `static/src/scss/guided_studio.scss` (493 lines)

- Root `.pbim.pbgs`: tokens `--pbgs-*` mapped on `--pbim-*` (`:1-25`); root is the scroller `height:100%; overflow-y:auto` (`:27-29`).
- Grid `236px minmax(0,1fr) 328px`, gap 20, padding 20 (`:87-90`); one-column variant `.pbgs-work--one` max 640px (`:91`).
- Sticky: top bar `top:0` (`:48-53`); rail `top:72px` (`:94`); side `top:72px; max-height: calc(100vh - 88px - var(--pbgs-chrome-top, 46px))`, 76px bottom room (LP30) (`:269-273`).
- Reusable classes for step bodies: `pbgs-card`, `pbgs-pad`, `pbgs-col`, `pbgs-stack`, `pbgs-grid` (auto-fit 210px), `pbgs-between`, `pbgs-f` (label+input field with `is-bad`, `em` required star, checkbox as switch), `pbgs-in`, `pbgs-hint` (+`--warn`, `--err`, `--quiet`), `pbgs-chip`, `pbgs-lab`, `pbgs-sub`, `pbgs-facts`, `pbgs-ready`, `pbgs-ring`, `pbgs-pv-h`, `pbgs-pv-nm`, `pbgs-pv-b`, `pbgs-fail`, `pbgs-btn` (+`--pri`, `--out`, `--ghost`, `--sm`, `--big`), `pbgs-link`, `pbgs-spin`, `pbgs-skel*`, `pbgs-scrim`/`pbgs-dlg` (`:123-333`).
- Modifiers: `pbgs--index`, `pbgs--notop`, `pbgs--wide` (side cards under the stage) (`:340-363`).
- Breakpoints: ≤1179px two columns `210px 1fr`, side cards below in 2 columns (`:446-452`); ≤759px one column, rail = horizontal strip, headings/status lines/bar/kbd hint hidden, top bar static (`:453-470`); reduced motion kills all animation (`:471`).
- Contrast: `--pbgs-quiet` (muted 85% + ink) for small text (`:486-492`; test_35).
- libsass: no bare `min()/max()` — write `unquote("min(...)")` (test_28 `test_static.py:160-161`; SF14).

#### A.8 i18n

- Shell strings are in its own catalogue (pot + vi_VN + id_ID, test_26 requires identical msgid sets and non-empty msgstr, placeholders kept) — `tests/test_static.py:97-117`.
- Shell must contain no screen words: test_23 forbids `leave|pay|employee|policy` in its XML text and `_t` strings (`test_static.py:40-48`).
- Consumer pattern: `import { _t } from "@web/core/l10n/translation";` exact; literal first argument; every `_t` msgid present in the consumer's `.pot` (`test_static.py:33-38`); template text nodes are extracted automatically.

#### A.9 Tests — `pb_guided_studio/tests/test_static.py` (366 lines)

Class `TestGuidedStudioStatic(TransactionCase)`, tag `@tagged('post_install', '-at_install', 'pb_leave_policy_studio')` (note: the shell's tests carry the leave tag) (`:13-14`). 14 methods, all static file reads:

| Test | Asserts | Ref |
|---|---|---|
| test_22 | no vendor word, no emoji, icons exist, `_t` import + literal + in pot | `:22-38` |
| test_23 | no screen-specific words | `:40-48` |
| test_24 | every animation has its `@keyframes` | `:52-62` |
| test_25 | P1 API names (props, slots, options, members) exist | `:64-95` |
| test_26 | catalogues complete in vi_VN / id_ID | `:97-117` |
| test_27 | current dot keeps indigo number | `:119-128` |
| test_28 | index-mode props additive; no bare `min(` | `:132-161` |
| test_29 | meter/fold/nextKey/backKey/GsRing/GsDone 2nd button additive | `:165-191` |
| test_30 | GsListEditor contract | `:195-229` |
| test_32 | list date + optional cells | `:231-242` |
| test_31 | GsField + list editor additive (older parts' props unchanged) | `:244-268` |
| test_33 | GsRowPanel additive | `:270-294` |
| test_34 | number-typo parser, panel Escape | `:296-334` |
| test_35 | small text ≥ 4.5:1 | `:336-366` |

No JS unit tests, no tours in the shell.

---

### 12.B. Consumers

#### B.1 Leave policies studio — module `pb_leave_setup` (confirmed)

| Item | Fact | Ref |
|---|---|---|
| Module version | `19.0.1.3.5`; depends incl. `pb_guided_studio`, `pb_hub`, `pb_import_kit` | `pb_leave_setup/__manifest__.py:31, 36-44` |
| Studio registry tag | `pb_leave_policy_studio` → `PbLeavePolicyStudio` | `static/src/js/policy_studio.js:537` |
| Studio action | `pb_leave_setup.action_pb_leave_policy_studio`, name "Leave policy", path `leave-policy` | `views/leave_setup_actions.xml:17-21` |
| List (home) tag / action | `pb_leave_policies` (`policy_home.js:57`); `action_pb_leave_policies`, path `leave-policies` (`leave_setup_actions.xml:12-16`); menu `pb_timeoff.menu_policy_editions` retargeted (`:22-24`) | |
| Constants | `MODEL = "pb.leave.policy.studio"`, `HOME`, `STUDIO` xmlids | `policy_home.js:9-11` |
| Opening | list → `doAction(STUDIO, {additionalContext:{pb_lp_edition:id||false}})` | `policy_home.js:45` |
| Start keys | id from `props.state.edition` / `router.current.edition` / `context.pb_lp_edition`; step from `props.state.step` / `context.pb_lp_step` / URL `step` (same action only); `policy_name` from URL | `policy_studio.js:42-50` |
| Files | js `policy_studio.js` (537), `policy_example.js` (129), `policy_home.js` (57), `policy_words.js` (136), `policy_link.js` (46); xml `policy_studio.xml` (135), `policy_example.xml` (21), `policy_home.xml` (31); scss `policy_studio.scss` (55, prefix `pblp-`) | `static/src/` |
| Manifest asset lines | `policy_studio.scss` `:58`, `policy_words.js` `:59`, `policy_home.js` `:60`, `policy_link.js` `:61`, `policy_example.js` `:62`, `policy_studio.js` `:63`, `policy_home.xml` `:64`, `policy_example.xml` `:65`, `policy_studio.xml` `:66` | `__manifest__.py:58-66` |
| Command palette | `palette.add("wf_leave_policies", …)` groups HR-holidays manager + HR manager | `static/src/js/leave_setup_palette.js:69-76` |

**Steps**: `policySteps()` returns 8 `{key, group, title, heading, lead, lockHint}` — `who, yearly, unused, exit, kinds` (required), `overtime, request` (optional), `check` (finish) (`policy_words.js:24-43`). Body = one `t-if/t-elif` chain on `studio.current.key` in one template (`policy_studio.xml:24-116`).

**Shell wiring** (`policy_studio.js:47-49`): `useGuidedStudio({steps, status, backXmlid:HOME, locked: key => !this.id && key !== "who", onLeaveStep: () => this.save(), primary: () => this.primary(), beforeLeave: () => this.beforeLeave(), dirty: () => this.state.dirty && !!this.id, inactive: () => !data || changeOpen || done})`. Template: `<GuidedStudio readonlyAction="lifecycleAction" studio crumbs backLabel chip readonly loading nextDisabled="!id and !whoReady">` (`policy_studio.xml:20`); slots `default`, `overlay` (own date dialog, `:118-127`), `facts` (`:128-131`), `example` (`:132`).

**Server facade** `pb.leave.policy.studio` (`AbstractModel`, `models/policy_studio.py:31-33`):

| Method | Signature → payload | Access | Ref |
|---|---|---|---|
| `home()` | `{can_manage, can_operate, policies:[row], ended, ended_policies}` | record rules on editions | `:78-118` |
| `load(edition_id)` | `{checks, family_fixed, can_manage, readonly, edition:{POLICY_FIELDS…, state, country, country_code, company}, status, kinds:[{KIND_FIELDS…, used_by}], base, limits_by_year, draft_id, people, year, user_id, context_company_id, stamp, today, prev_end, currency:{symbol,position,digits}, countries, companies}` | `_policy()` → `check_access('read')` | `:140-164`, `:49-54` |
| `blank()` | same shape for a new record (one Annual line, defaults from `default_get`, `Model.new()` for derived numbers) | `_gate()` | `:216-238` |
| `save(edition_id, vals, kinds)` | `edition_id=False` → **create**; else write (draft only, `lock_for_update`); whitelist `POLICY_FIELDS`; returns `load(id)` + `changed_by`, or refusal `{ok:False, step:int(1-based), field, message}`; locked → `{…, locked:True}` | `_gate()`, `check_access('write')`, company ∈ `env.companies` else `AccessError` | `:267-336`, `:170-174` |
| `carry_limits(vals)` | list of 4 numbers (live side-effect-free helper) | read access | `:338-` |
| `example(vals, kinds, kind, inputs)` | per-kind numbers; bad input → `{ok:False, message}`; writes nothing | read access | `:352-` (method at `:353`) |
| `checks(edition_id)` | `[{kind, title, line, step}]` | read | `:492-495`, rows `:450-490` |
| `start_change(edition_id, start_date)` | `{ok, id}` or refusal; advisory lock + committed-draft check (LP26) | gate + write | `:510-532` |
| `publish(edition_id)` | blockers → `{ok:False, checks}`; ok → `{ok, id, name, starts, prev_end, people}` | gate + write + family lock | `:534-557` |
| `set_end(edition_id, end_date)` / `delete_draft(edition_id)` | `load()` / `{ok:True}` | gate | `:559-590` |

Access gate: `_can_manage()` = superuser or `hr_holidays.group_hr_holidays_manager` or `hr.group_hr_manager` (`:35-41`); `_gate()` raises `AccessError` with a plain sentence (`:166-168`). Model writes run `with_context(lang='en_US')` inside `cr.savepoint()` so model errors can be matched and re-worded per step by `_error()` (`:176-214`, `:324-336`).

**Save/autosave**: one in-flight save promise (`save()`, js `:161-164`); `saveEdits()` loops while dirty with a revision counter, client `validate()` first (`:165-209`, `:210-253`); `markDirty()` sets `"unsaved"` and retries a failed save after 250 ms (`:109-117`); `_stamp` = `write_date` → "Changed by X a moment ago" band (`:219, :242`; server `:305-306`). Brand-new record: steps 2–8 locked until step 1 saves; unsaved step-1 answers mirrored to `sessionStorage` `pb_lp_new:<company>:<user>` (`:76-102`). `beforeLeave` saves or asks via `studio.confirm` (`:254-260`).

**Right-hand cards**: `facts` slot = white card: SVG ring (`studio.count/7`), "The policy so far", 6 facts (`get facts`, js `:487-492`), readiness `GsChecklist rows="health"` (`:302-310`) — xml `:128-131`. `example` slot = `PolicyExample` (`policy_example.js:10-129`, xml `policy_example.xml:3-20`) wrapping `GsExample` + `GsYearStrip`/`GsSplitBar`; kind follows the step (`get kind`, `:30`); 250 ms debounce via `studio.later("example",…)` and `studio.ask("example", …)` calling server `example` (`:40-64`); own inputs in slot `inputs`.

**Validation / errors**: client or server refusal → `state.err = {step, field, message}` → `studio.select(step)` (`:236`), amber band `pbgs-hint--warn role=alert` at top of the stage (`policy_studio.xml:23`), field error under the input (`PolicyField` `error` prop, xml `:14`), rail step forced `warn` (`policy_studio.js:334`). `AccessError` → toast (`:224`, `:405`). Last step: `GsChecklist` with "Go to step n" jumps (`:345-349`); `blocked` (any `bad` row or failed check) disables Publish (`:348`; xml `:113`).

**Finish → navigation**: `publish()` (`:418-434`) → `state.done` → `GsDone` outside the shell (xml `:19`); `onBack: studio.exit()` (back to the list via `backXmlid`), `onOpen: moveTo(id,"who")` (`:442-448`). Delete draft → `studio.exit()` (`:439`).

**Tests** (all `@tagged('post_install','-at_install','pb_leave_policy_studio')`, TransactionCase, no tours/HttpCase for the studio):

| File | What | Ref |
|---|---|---|
| `tests/test_policy_studio.py` | T-01..T-20: family list, reader visibility, 4 answers before create, whitelist, annual line sync, lock + role gate, plain refusals + rollback, examples (join/carry/exit), read-only examples write nothing, start_change reuse, atomic publish, check rows, blockers, end/delete | `:8-296` |
| `tests/test_policy_static.py` | screen words (forbidden jargon + vendor), icons, `_t`, catalogues in 3 files (polib), action tags registered in JS and XML, palette groups, policy links widget | `:16-82` |
| `tests/test_leavefix_access.py` | HR-manager gate A15 (a1–a7) | `:11-165` |
| `tests/test_leavefix_studio.py` | step-7 notice box | `:8-58` |

#### B.2 Add employee — module `pb_new_hire` (confirmed)

| Item | Fact | Ref |
|---|---|---|
| Module version | `19.0.1.10.4`; **depends on `pb_hiring`** (so `pb_hiring` can never import from `pb_new_hire`) | `pb_new_hire/__manifest__.py:49, 84` |
| Registry tag | `pb_new_hire_studio` → `NewHireStudio` | `static/src/js/new_hire_studio.js:1714` |
| Action | `pb_new_hire.action_new_hire_studio`, name "Add employee", path `add-employee` | `views/studio_action.xml:6-10` |
| Old door | `pb_onboard_wizard` re-registered `{force:true}` → `doAction(ACTION_XMLID, {stackPosition:"replaceCurrentAction"})` | `static/src/js/takeover.js:22-41` |
| Constants | `MODEL="pb.new.hire"`, `ACTION_XMLID`, `STUDIO_TAG` | `static/src/js/studio_util.js:20-22` |
| Files | root `new_hire_studio.js` (1714), `studio_util.js`, one component per step `step_who|role|pay|sched|docs|welcome|check|soon.js`, `record_panel.js`; one xml `new_hire_studio.xml` (1282); scss `new_hire_studio.scss` (712, prefix `pbnh-`, "Never restyle a `pbgs-` class here" `:7-8`) | |
| Manifest asset lines | scss `:99`, util `:100`, steps `:101-108`, record panel `:109`, root `:110`, takeover `:111`, xml `:112` | `__manifest__.py:98-121` |

**Steps**: `stepList()` → 7 `{key, n, req?, group, title, next}` (`new_hire_studio.js:98-108`); no `heading/lead` (shell `header="false"`; each step template draws its own eyebrow/h1). Each step is its own component receiving one `api` object (`:168-225`), e.g. `StepWho` props `{api: Object}` (`step_who.js:15-22`); root template switches components on `nh.step` (`new_hire_studio.xml:84-94`).

**Shell wiring** (`new_hire_studio.js:231-242`): `useGuidedStudio({steps, status, initialStep: () => asked, scroll:"smooth", capture:true, onSelect: (key,from) => onStepSelect, primary, beforeLeave, dirty: () => false, inactive: () => keysOff()})`. Template: `GuidedStudio rootClass="'pbnh'" header="false" showSaved="false" kbdHint backTitles loading state="!nh.data or noTeams" readonly="!nh.data" skip="skipShown" footer="!nh.result" railCoach asideCoach asideClass="'pbgs-side--one'" asideLabel.translate toastClose progressClass` with slots `back` (HubBackChip), `crumb`, `skeleton`, `state` (denied / load error / no team), `default`, `facts` (`new_hire_studio.xml:12-101`).

**Server facade** `pb.new.hire` (`AbstractModel`, `models/studio.py:120-122`; extended by `_inherit` in 9 more files, e.g. `payslip_example.py:110`, `hiring.py:98`, `places.py:38`):

| Method | Signature → payload | Ref |
|---|---|---|
| `load(prefill=None)` | `{can_send, company:{id,name,country_code}, user:{id,name}, today, countries, currencies, teams, jobs, managers, sites, nationalities, approval:{needs,with_whom,problem}, features, mail_on, draft, default_country, places}` | `studio.py:297-375` (extended `hiring.py:134`) |
| `send(draft, files=None)` | `draft` filtered by `DRAFT_KEYS` (`:59-80`); `_validate` → refusal `{ok:False, step:<step key>, field, message}` (`:771-772`, `:814-`); else ONE `pb.newhire.proposal.propose('employee', …)` and returns `proposal.answer()` + `employee_id, employee_name, contract_id` | `:977-1023` |
| `withdraw(proposal_id, reason='')` | `{ok, message}` | `:1026-1040` |
| helpers | `team_defaults(department_id)` `:379`, `decides(...)` `:571`, `usual_answers(config_id)` `:664`, `pay_hint(...)` `:690`, `find_people(query,limit)` `:732`, `check_person(name, work_email)` `:746`, `places(...)` `places.py:166`, `payslip_example(draft)` `payslip_example.py:114`, `hiring_offers()` `hiring.py:253`, `offer_draft(id)` `:268`, `many_at_once()` `:483` | |

Access: every public method starts `self._gate()` → `require_hr(env)` = superuser or `hr.group_hr_user` / `hr.group_hr_manager`, else `AccessError` with a plain sentence (`studio.py:125-127`; `pb_people_advanced/models/newhire_approval.py:49-63`); company read with `sudo()` AFTER the gate (`studio.py:25-27, 129-131`).

**Save model**: nothing written before Send (`new_hire_studio.js:11-17`); draft mirrored to `sessionStorage` `pb_nh_draft:<company>:<user>` (`:294-326`), restored with an info toast + "Start again" action (`:374-389`); `dirty: () => false`; `beforeLeave` asks only if a name was typed (`:1665-1679`) via `studio.confirm({…, safe:"cancel", scrimCancels:true, align:"end"})` (`:1683-1685`). Shell's Saved indicator hidden.

**Right-hand card**: `facts` slot only = `RecordPanel` (`record_panel.js:12`; xml `:96-99`, template `:1196-`) — ring, facts, readiness, and its OWN dark payslip card `pbnh-pvo` (not `GsExample`, xml `:1242-`). Example = server `payslip_example(draft)` (real records in a rolled-back savepoint), 500 ms debounce, one request in flight, `{busy}` retried 600 ms × 8 (`new_hire_studio.js:78-82, 512-560`).

**Status**: `status(key)` (`:1327-1397`): not ready → `warn` + what is missing; ready, not seen → `todo` "Suggested. Check it"; seen → `done` + live summary. `ready = who && role && pay` (`:1323`); `sendable` adds own-field and document gaps (`:1325`).

**Validation / errors**: `nh.fieldErr[field]`; server refusal → `go(res.step, res.field)` + error toast (`:1546-1555`); refusal band on the Check step with "Fix it" (`new_hire_studio.xml:1175-1180`); approval problem blocks Send (`:1539`).

**Finish → navigation**: `nh.result` → done card inside `StepCheck` (shell footer hidden) with Open the record (`doAction({type:"ir.actions.client", tag:"pb_people", params:{emp}})`, `:1647-1656`), See new joiners, Print slip, Withdraw (`:1572-1594`), Add another person (`again`, `:1596-1645`), Back to Employees (`goBack` with fallback xmlid, `:1658-1662`) — xml `:1090-1116`.

**Tests**: tag `('post_install','-at_install','newhire')` (and `'paybuilder'` in `test_pay_builder.py:6`); `tests/test_static.py:44-184` (S1 no vendor word, S2 icons, S3 emoji, S4 `_t` import, S6 strings in pot, S5 action tags `:118-125`, contrast tidy tests); `tests/test_new_hire.py` (`NewHireCommon` `:17`; seams T01–T04, validation and gates T11 `:267`, send fast lane / second person / reject / withdraw / org-chart fill `:338-508`), plus `test_docs, test_invite, test_welcome, test_payslip_example, test_hiring, test_p5a, test_p7, test_p8, test_p8_more, test_pscheme` (`tests/__init__.py:2-14`). **No tours / JS tests** (grep for `start_tour`/`web_tour` in `pb_new_hire`, `pb_leave_setup`, `pb_guided_studio`, `pb_hiring`: none).

#### B.3 `pb_hiring`'s existing uses of the shell

**(a) `premium_records.js` — native record forms (`js_class="pb_hire_record"`)**
- Registers a form view `pb_hire_record` = `{...formView, Controller: HiringController, Renderer: HiringRenderer}` (`pb_hiring/static/src/js/premium_records.js:126`). `HiringRenderer` swaps `Notebook` for `HiringSections` (`:123-125`), a `Notebook` subclass whose template renders `GuidedStudio` (`:58-60`; `static/src/xml/premium_records.xml:3-43`).
- Only when the notebook has `class="pb-hire-sections"` and the model is in `screens` (`premium_records.xml:4`; `screens` table for 11 models incl. `pb.hiring.requisition`, `hr.applicant`, `pb.hiring.offer` at `premium_records.js:16-28`).
- Passes a **hand-built plain object** as `studio` (not `useGuidedStudio`): `{steps, current, index, state:{step}, status, locked, go, back, _attach, _detach}` (`:75-83`); steps = notebook pages `{key, title, name, fields}` (`:70-72`); status = `warn` for invalid pages else first filled field value (`:84-91`). Works only because `readonly="true"` hides progress/Saved/Skip (missing `count`, `exit`, `primary`, `rootEl`, `toast`, `confirm`).
- Template: `readonly="true" header="false" rootClass="'phr-studio'"`; slots `back` (icon), `crumb` (title), `top-extra` (Saved/Unsaved + Save changes), `primary` (Next / Save changes), `facts` ("At a glance"), `example` (per-model preview) (`premium_records.xml:5-42`). Save = `FormController.saveButtonClicked()` via `useSubEnv` (`premium_records.js:48-54, 113-120`).
- Views: `pb_hiring/views/premium_views.xml` (e.g. `:10, :38` `js_class` on inherited forms; `:339` on new forms).
- Assets `pb_hiring/__manifest__.py:285-287`; SCSS `static/src/scss/premium_records.scss` restyles `.pbgs-*` under `.phr-studio` (`:13-37`).

**(b) `linkedin_job_slots.js` — a real client action on the shell**
- Tag `pb_hiring_linkedin_slots` (`static/src/js/linkedin_job_slots.js:104`), action `pb_hiring.action_linkedin_job_slots`, path `linkedin-job-slots` (`views/connections_views.xml:17-21`).
- 5 steps built inline (`:19-25`), `useGuidedStudio({steps, backXmlid:'pb_hiring.action_job_boards', status, onLeaveStep: storeSlots, beforeLeave: storeSlots, primary})` (`:31-37`); server `pb.hiring.job_board_guide('linkedin')` / `linkedin_slot_setup(values)` (`:40, :74`); parts `GsBigNumber`, `GsExample` (`:8`). Template uses `t-key="studio.current.key"` on `GuidedStudio` and literal `crumbs="['Hiring','LinkedIn Job Slots']"` (`static/src/xml/linkedin_job_slots.xml:5-6`).
- Assets `pb_hiring/__manifest__.py:322, 343`. Test: `tests/test_board_catalogue.py:131` (server side).

#### B.4 Other consumers (one line each)

| Module (version) | Screen | Shell parts used | Ref |
|---|---|---|---|
| `pb_settings` (19.0.1.20.3) | Settings page (index mode) `SettingsStudio`; in-place settings and inline rows | `GuidedStudio`+`useGuidedStudio` (`index`, `dotIcons`, `meter`), `GsDone`, `GsRing`; inline: `GsChoiceTiles`, `GsField`, `GsSwitchRow`; in-place: `GsField`, `GsRowPanel`, `GsSwitchRow`, `GsListEditor`, `GS_LIST_PAGE` | `pb_settings/static/src/js/settings_studio.js:42-44, 298, 338`; `settings_studio.xml:10`; `settings_inline.js:26`; `settings_inplace.js:83-84` |
| `pb_workforce_setup` (19.0.1.9.3) | Workforce setup studio, tag `pb_workforce_setup_studio` | `GuidedStudio`+`useGuidedStudio` (`onLeaveStep` = step guards that save, `arrowsMove`, `onSelect`) | `setup_studio.js:29, 175-188, 566`; `views/setup_action.xml:7` |
| `pb_attendance_policy` (19.0.1.4.4) | Work rules one-page editor, tag `pb_work_rules` (no rail) | `GsField`, `GsSwitchRow`, `GsExample` only | `work_rules.js:6-7, 12, 208` |
| `pb_group` (19.0.2.6.0) | Grouping studio, tag `pb_grouping_studio`, model `pb.group.room` | `GuidedStudio`+`useGuidedStudio`, `GsChecklist`, `GsDone`, `GsExample` | `grouping_studio.js:25-29, 87-93, 611`; `views/pb_group_action.xml:32-34` |
| `pb_me_portal_comm` (19.0.1.2.0) | Announcement editor `WallStudio` (5 steps), embedded in the HR comms workspace lens, not a client action | `GuidedStudio`+`useGuidedStudio` (`onLeaveStep` save, `dirty`) | `backend/studio.js:3-6, 14-20, 34, 49-55`; `backend/workspace.js:17, 36` |

---

### 12.C. Rules and gotchas a builder of a new studio MUST know

#### C.1 `docs/design/GUIDED_STUDIO_STANDARD.md`

| Id | Rule | Ref |
|---|---|---|
| GS-1 | Binding on every new/rebuilt configuration screen; design/handover must cite the file | `:3-4` |
| GS-2 | Shared product wording: no customer names / client notes on screens; help works for every tenant | `:24` |
| GS-3 | Owner 2026-12-09: plain English; do not force a multi-step journey when rules read better together (overrides step count/rail for that workflow) | `:26` |
| GS-4 | Use when ONE thing with 3+ decisions / 8+ fields; never a stock notebook form for customer configuration | `:28-39` |
| GS-5 | **5 to 8 steps. More than 8 means the thing is two things: split it.** (a ten-step studio breaks this unless the owner rules otherwise) | `:73` |
| GS-6 | Groups Required · Optional, with defaults · Finish; optional steps must have working defaults | `:71-72` |
| GS-7 | Live one-line status in the person's own data, not "Completed" | `:76-77` |
| GS-8 | Every step clickable at any time; nothing locked; required-ness checked on the last step (LP deviates: steps locked until step 1 saves, `policy_studio.js:48`) | `:78-79`, `:126` |
| GS-9 | Last step = "Check and \<verb\>" | `:80` |
| GS-10 | Eyebrow, question h1, ≤1 lead line; choice tiles not dropdowns; big number for the key number | `:83-86` |
| GS-11 | Word budget: title + ONE line (~8 words); no paragraph; problems first in an amber band | `:87-89` |
| GS-12 | Footer: ghost Back left, ONE solid primary right ("Save and continue"; last step the real verb) | `:90-91` |
| GS-13 | Side card 1 "THE \<THING\> SO FAR": ring, name, 5–7 facts ("Not set" grey), readiness checklist | `:95-97` |
| GS-14 | Side card 2 "TRY IT": follows the step, 1–3 inputs, picture, ONE big result, 3–5 rows; never saves; "decided by a person" in words | `:98-102` |
| GS-15 | **Example uses the same sums the product will use (server or shared helper); disagreement is a defect** | `:104-105`, `:221` |
| GS-16 | Saving: every step saves a draft on leave; "Saved" shown; leaving never loses work; draft reopens at first unfinished step | `:125` |
| GS-17 | Last step: issues with "Go to step n"; blockers disable primary, warnings do not; "What changes" when editing; numbered "what happens next" | `:127` |
| GS-18 | After primary: done card, one sentence, back-to-list + open-the-thing | `:128` |
| GS-19 | Live record = same screen read-only; next real action in top bar | `:129` |
| GS-20 | Server refusals on the causing step, plain words; never a raw pop-up | `:130` |
| GS-21 | Empty: defaults filled, side cards drawn with "Not set"; loading = 3-column skeleton, example dims | `:131-132` |
| GS-22 | Tokens table; display face renders Inter 800 — do not add a font | `:134-155` |
| GS-23 | Widths ≥1180 / 760–1179 / <760; nothing scrolls sideways except the rail strip | `:159-167` |
| GS-24 | Motion with purpose; reduced motion; Alt+↓/↑, Ctrl/⌘+Enter; `nav`/`main`/`aside`; colour never the only signal | `:169-175` |
| GS-25 | Words: screen words; step titles nouns, headings questions; buttons say what happens; "0 = no limit"; no "Odoo" | `:177-182` |
| GS-26 | **Use the shell; do not copy it.** Own prefix + `rootClass`; **never restyle a `pbgs-` class from a screen stylesheet — add a shell modifier instead** | `:212-220` |
| GS-27 | Static tests to clone: no vendor name, icons exist, no emoji, exact `_t` import + literal, every string in `.pot` | `:222-223` |
| GS-28 | Review checklist (12 items), incl. browser walk with console open on every step | `:225-239` |

#### C.2 `docs/handovers/leavepolicy/LEAVEPOLICY_LEDGER.md`

| Id | Rule / gotcha (terse) | Ref |
|---|---|---|
| R1 | White-label, incl. manifest name/summary and `.po` msgstr | `:9` |
| R2/R3 | Standard binding; title + ONE line, rest behind info/fold | `:10-11` |
| R4 | Plain-word vocabulary only (no jargon list) | `:12` |
| R5 | Design bar; Lucide only, no emoji, no gradients, ONE solid primary per bar | `:13` |
| R6 | One addons dir; five DBs; never abm; release via `tools/release.sh`; read `/opt/deploy-notes.md` | `:14` |
| R7 | en + vi_VN + id_ID for every new string from the start | `:15` |
| R8 | Not done until used in a real browser with console open, all states, widths, 3 languages, keyboard, reduced motion | `:16` |
| R9 | One feature = one commit, explicit staging, pushed; no credentials / client data; demo records prefixed DEMO | `:17` |
| R10 | Never delete payobook demo data; nothing created/changed on rize or sudima | `:18` |
| R11 | Build in a worktree from `origin/19.1` | `:19` |
| A1 | Shared shell module; screen prefix | `:38` |
| A2 | Screen behind an `AbstractModel` facade in the owning module | `:39` |
| A8 | Example through pure helpers shared with the real code path | `:45` |
| A11 | Visited-step state per session; reopened draft lands on first step needing something | `:48` |
| A12 | Stock views may remain only off-menu as fallback | `:49` |
| A15 / LP32 | Group gates: separate "can manage" vs "can operate" flags; HR manager ≠ Time Off admin | `:52`, `:89` |
| LP4 | Unique rules count drafts (copy/date collisions) | `:61` |
| LP5 | Model "today" = server date (UTC) vs person's today: treat the model refusal as truth, show in plain words | `:62` |
| LP6 | Never call locking/posting operations for an example | `:63` |
| LP11 | A client action loses generic form patches (breadcrumb "Back", workflow links): use `pb_hub` back helpers | `:68` |
| LP12 | Never a new `markup()` per render (cache icons); no loop vars `lt/gt/and/or`; no JS globals in templates | `:69` |
| LP13 | Sass `min()/max()` break the bundle: `calc()` / `unquote` | `:70` |
| LP14 | New asset file must be added to the manifest + version bump; asset attachments cleared per DB | `:71` |
| LP15 | `.po` entry needs `#. module:`, `#. odoo-javascript`/`-python`, `#: code:addons/…:0`; append as text, never `polib.save()` | `:72` |
| LP16 | Wrong service name / JS global in a template blanks the web client with no server error | `:73` |
| LP17 | Never run tests while live service stopped; `--test-enable` hangs after post-tests; post_install tests run only for `-u` modules | `:74` |
| LP18 | Taken prefixes `pbsk-`, `pbnh-`, `pbws-`, `pbu-fl-`, `pbgs-`, `pblp-`: grep a new one free | `:75` |
| LP23 | A new `.pot` must include existing catalogue entries (omitted ones drop from runtime dictionary) | `:80` |
| LP25 | Keep the open record id in shared reactive state (template callbacks may run with another render context) | `:82` |
| LP26 | Lock + fresh committed read before copy (snapshot held while waiting for the lock) | `:83` |
| LP29 | New stored field with default fills existing rows by raw SQL (no write) | `:86` |
| LP30 | Side column height subtracts the 46px app bar (`--pbgs-chrome-top`) + 76px room | `:87` |
| LP31 | Local Chrome walks: use `name.localhost`, cookies per host; check catalogue via `/web/webclient/translations?lang=…` | `:88` |

#### C.3 `LEAVEPOLICY_FACTS.md` (still-relevant items)

| Id | Fact | Ref |
|---|---|---|
| F14 | Root is the scroller; sticky offsets | `:104-106` |
| F21 | URL step via `updateActionState`; h1 focus after step change | `:166-172` |
| F22 | Two save models: Add employee saves nothing until Send (sessionStorage); Workforce setup saves per step | `:173-177` |
| F23 | Sequence-guarded replies (`ask`) + debounce (`later`) | `:178-179` |
| F27 | Heavy example pattern = real records in rolled-back savepoint + advisory lock + cache | `:194-199` |
| F28 | Pure helpers + plain RPC are enough when maths exist | `:200-201` |
| F31 | Payobook sidebar stays for actions whose tag/xmlid starts `pb_` or `res_model` starts `pb.` | `:214-216` |
| F32 | Back: `HubBackChip`/`hubBack`/`goBack` (`pb_hub`) | `:217-219` |
| F34 | `ic()` returns a new `markup()` per call; unknown icon name silently draws a tick | `:229-233` |
| F36 | i18n: plain text nodes one sentence each; `_t` literal with `%(key)s` | `:248-253` |
| F37/F38 | Static tests to clone; no JS tests/tours anywhere — front-end proof is a browser walk | `:254-260` |
| F39 | Test command convention; `--test-enable` hangs after post-tests | `:261-266` |
| F93 | Manrope never loaded; headings are Inter | `:737-738` |
| F103 | Client action replacing a form loses workflow header buttons and Payobook breadcrumb | `:775-777` |

#### C.4 `LEAVEPOLICY_BUILD_HANDOVER.md` (skim)

- Planned shell API (`:90-110`) differs from as-built: `saved` lives at `studio.state.saved` and is set by the consumer; the shell has no save call. Use section A of this file, not the handover.
- Binding non-goal then: no change to Add employee / Workforce / Updates flow (`:35`) — since superseded by SHELLMOVE.
- Facade gate pattern: every writing method starts with the gate, raises `AccessError`; no `sudo()` except counts (`:116-119`).
- Plain-word refusal map + "client-side validation mirrors the same rules" (`:194-214`).
- Client state rules: dirty per step, `onLeaveStep` saves, refusal keeps the person on the step and turns the rail amber; new record = nothing saved until step 1 complete; sessionStorage key per company+user (`:237-241`).

#### C.5 `LEAVEPOLICY_REPORT.md`

- Shell supplies chrome/navigation/keys/confirm/example parts; **each screen still supplies field bindings, validation, draft persistence, resume point, conflict recovery and example calculation** (`:172-174`).
- Widths verified 1440/1180/1024/820/390; 236/736/328 measured at 1440 (`:154`, `:236`).
- A generic card colour overrode the publish card: watch specificity — LP uses `.pbim.pbgs .pblp-publish` (`:236`; `policy_studio.scss:37-47`).
- Test run used disposable DB copies; command at `:220-228`.

#### C.6 `LEAVEFIX_REPORT.md`

- LP30 deviation: side-column height fix (`:87-90`).
- Access widening done by a dedicated `_policy_editor` gate on the model's write paths only; "Also here" links follow a narrower `can_operate` flag (`:56-66`).
- New field label reused an existing "Days" catalogue entry instead of adding a duplicate (`:94-95`).
- Browser walk notes: Chrome auto-translate rewrites vi pages; check catalogue instead (`:106-108`).

#### C.7 Shell-specific gotchas from code / SHELLMOVE / SETTINGSFLOW (cited in the shell source)

| Id | Gotcha | Ref |
|---|---|---|
| S123 | Setting studio state from a step's `onWillStart` → reload loop; focus via bare rAF can run before patch (shell focuses after patch via `turn` effect) | `docs/handovers/shellmove/SHELLMOVE_FACTS.md:381`; `guided_studio.js:73, 136-153` |
| D2–D5 | `beforeLeave` default true; keys ignored outside the root; a11y on progress/dialog; URL step only for own action | `docs/handovers/shellmove/SHELLMOVE_P1_REPORT.md:108-111` |
| SF-R9 | Shell changes must be additive props/slots whose default leaves every screen unchanged | `docs/handovers/settingsflow/SETTINGSFLOW_LEDGER.md:19` |
| SF14 | Bare `min()` fails the WHOLE asset bundle | `SETTINGSFLOW_LEDGER.md:47` |
| G-1 | `useGuidedStudio` reads `props.action` / `updateActionState` of the calling component → call it in the client action root | `guided_studio.js:26-28, 32, 79` |
| G-2 | `studio.ask` does not catch errors | `guided_studio.js:90-95` |
| G-3 | `state.saved` starts `"saved"`; a new unsaved record must set `"unsaved"` | `guided_studio.js:35`; `policy_studio.js:283` |
| G-4 | No built-in primary on the last step (`primaryShown`); put the final verb in the body or slot `primary` | `guided_studio.js:288`; xml `:49` |
| G-5 | Refusal `step` type differs: LP = 1-based integer, NH = step key. Pick one and document it | `policy_studio.py:170-171`; `studio.py:771-772` |
| G-6 | Literal strings inside attribute expressions (e.g. `crumbs="['Hiring', …]"`) are not extracted for translation — use `_t` getters or `prop.translate="…"` (extraction behaviour NOT VERIFIED by a run) | `linkedin_job_slots.xml:5`; `new_hire_studio.xml:16`; `policy_studio.js:269` |

---

### 12.D. Precedent to clone for a ten-step record-creation studio

**Recommended: Leave policies studio (`pb_leave_setup`: `policy_studio.js` + `policy_studio.xml` + `models/policy_studio.py`).**

- It is the only consumer that **creates a record of a real model through an `AbstractModel` facade from a client action and then keeps editing it as a draft**: `blank()` → `save(False, vals, lines)` creates (`policy_studio.py:216-238, 267-336`), later saves write; refusals come back as `{ok:false, step, field, message}` already re-worded per step (`:170-214`); gate + `check_access` + savepoint + `lang=en_US` writes are all in place.
- It uses the shell **as designed and as the standard demands**: steps with `heading/lead/group/lockHint` (shell draws eyebrow/h1/lead), draft-saves on `onLeaveStep` with the top-bar Saved indicator and revision-safe single in-flight save (`policy_studio.js:47-49, 109-117, 161-253`), `beforeLeave` save-or-ask, `GsExample` driven by a server `example()` that saves nothing, `GsChecklist` on side and last step, `GsDone` with back/open (`policy_studio.xml:19-20, 128-132`).
- It is small enough to clone (JS 537 + XML 135 + Python 590 lines vs Add employee 1,714 + 1,282 + 1,040) and has the full static + facade test set to copy (`tests/test_policy_studio.py`, `tests/test_policy_static.py`).

**Borrow from Add employee (but do not import — `pb_new_hire` depends on `pb_hiring`, `pb_new_hire/__manifest__.py:84`):** one component per step with a single `api` object (`new_hire_studio.js:168-225`; `step_who.js:15-22`) — better than one long `t-elif` chain for ten steps; `onSelect` + `seen` for "green on arrival"; Send-once through an approval proposal if the role must be approved before it exists (`studio.py:977-1023`).

**Do NOT copy:**
- LP: the single-template `t-elif` chain for every step (`policy_studio.xml:24-116`); `luxon` and `document.querySelector` globals and the hand-made date dialog with its own focus trap (`policy_studio.js:373-388`; use `studio.confirm` / `GsRowPanel`); the local `PolicyField` (`:15-29`; use `GsField` or own field under the new prefix); locking steps 2–n before the first save if the owner holds GS-8 strictly (`:48`).
- NH: its duplicated `--pbnh-*` token block and per-template typed eyebrows (`header="false"`) (`new_hire_studio.scss:13-`; `new_hire_studio.xml:13`); `dirty: () => false`; its own Enter-key handler (`new_hire_studio.js:252, 1476-1499`); the 1,714-line root.
- `pb_hiring` premium records: the hand-built fake `studio` object and `readonly="true"` hack (`premium_records.js:75-83`; `premium_records.xml:5`), and restyling `.pbgs-*` from a screen stylesheet (`premium_records.scss:13-37`, violates GS-26).
- LinkedIn slots: `t-key="studio.current.key"` on `GuidedStudio` (remounts the whole shell per step) and untranslated literal crumbs (`linkedin_job_slots.xml:5`).
- Shell test tag `pb_leave_policy_studio` on shell tests — give the new screen its own tag.
- Ten steps itself: GS-5 caps at 8 (`GUIDED_STUDIO_STANDARD.md:73`) — needs an owner ruling or a split.

---

## 13. The existing native nine-step form, Details tab and quick dialog

Paths repo-relative.

### 13.0 Location check of the three to-be-retired surfaces

| Surface | Claimed | Verified |
|---|---|---|
| (a) Quick "Open a role" dialog, template | `hiring_requests_p3.xml` ~181-205 | YES — `pb_hiring.P3Overlays` starts `pb_hiring/static/src/xml/hiring_requests_p3.xml:179`; the dialog is lines 181-205 (`t-if="state.openingRole"`, `aria-label="Open a role"` :183) |
| (a) JS | `hiring_requests_p3.js` ~25-54 | YES — `startOpenRole()` :25-32, `saveOpenRole()` :34-54 (a `patch(PbHiringBoard.prototype, …)` :23) |
| (b) Details tab template | `hiring_board.xml` ~1039 | YES — `t-name="pb_hiring.RoleDetails"` `pb_hiring/static/src/xml/hiring_board.xml:1039`; mounted from `pb_hiring/static/src/xml/hiring_board_p1.xml:190-192` (`state.roleTab === 'details'`) |
| (b) sub-tab list | `hiring_board.js` ~1667 | YES — `get detailSections()` `pb_hiring/static/src/js/hiring_board.js:1667-1673` |
| (c) native form base | `views/hiring_views.xml` ~54 | YES — `view_pb_hiring_requisition_form` `pb_hiring/views/hiring_views.xml:54-212`. NOTE: the base form has NO `js_class`; it is added by the inherit below |
| (c) js_class inherit | `views/premium_views.xml` ~31 | YES — record `premium_request` `pb_hiring/views/premium_views.xml:31-61`, priority 95, sets `js_class="pb_hire_record"` :38 |
| (c) JS | `premium_records.js` ~58-121 | YES — `HiringSections extends Notebook` :58-121, `HiringController` :48-54, registered `pb_hire_record` :126. The renderer replaces the form's `<notebook>` with the shared `GuidedStudio` (`@pb_guided_studio/js/guided_studio`, import :13) — each notebook page becomes a "step". Screen config for requisitions :18 (facts `title, department_id, country_id, headcount, recruiter_id`, preview label "Budget check") |

---

### 13.x Fields, steps, sub-tabs, buttons, RPCs

### 13.1 Native nine-step form (`js_class="pb_hire_record"`)

How the nine steps come about (inherit order = priority, then id; premium_request is priority 95 so it runs LAST and moves already-extended groups):
- Base notebook pages: Stages, Job descriptions, Adverts, Referrals, Anything else (`hiring_views.xml:151-206`).
- `view_pb_hiring_requisition_form_a2` appends page **Interviews** inside the notebook (`pb_hiring/views/interview_views.xml:423-449`).
- `premium_request` inserts **Role details**, **Budget**, **Hiring team** before page 1 and MOVES the sheet groups into them (`premium_views.xml:43-60`).
- Final step order: 1 Role details · 2 Budget · 3 Hiring team · 4 Stages · 5 Job descriptions · 6 Adverts · 7 Referrals · 8 Anything else · 9 Interviews.
- Outside the steps (stays on the sheet): header buttons + statusbar (`hiring_views.xml:59-85`), stat buttons (`:87-97`), title block `name` (readonly) + `title` (`:98-102`), `<chatter/>` (`:209`).

Field labels below are the model `string=` (with def location). Extra fields from other modules are marked.

| Step | Fields (technical — label) | Source |
|---|---|---|
| (sheet title) | `name` — Reference (readonly) `requisition.py:118`; `title` — What the role is called (required) `requisition.py:120` | `hiring_views.xml:99-101` |
| 1 Role details | group "About the role": `role_type` — Why it is needed (required, default new_role) `requisition.py:124`; `department_id` — Which part of the business (required) `:130`; **`pb_plan_id` — From the plan** (pb_plan_hiring, invisible when empty, groups decision room) `pb_plan_hiring/views/plan_hiring_views.xml:9-10`, field `pb_plan_hiring/models/plan_hiring.py:36`; `headcount` — How many people (required) `:138`; `location` — Where they would work `:137`; `country_id` — Country `:136`; `target_start_date` — Wanted by `:140`. Group "What the person needs to be able to do": `requirements` `:159`; then (journey inherit, `pb_hiring/views/journey_views.xml:19`) `pb_target_close_date` — Target position closing date `journey.py:549`; `pb_role_level` — Role level / seniority `:550`; `pb_assignment` — Include an assignment `:551`; `pb_jd_file` — Job description attachment `:552` (+ `pb_jd_filename` invisible `:553`); `pb_assignment_file` — Assignment attachment `:554` (invisible unless pb_assignment; + filename `:555`) | `hiring_views.xml:104-112,146-149`; move `premium_views.xml:47-50` |
| 2 Budget | group "The money": `request_state` — The request (readonly) `requests_p3.py:290`; `budget_cost` — What it is expected to cost `requisition.py:168`; `budget_confirmed` — Confirmed budget `requests_p3.py:334`; `budget_agreement` — Budget (selection, "blocks nothing") `requests_p3.py:339`; `currency_id` — Currency (groups `base.group_multi_currency`) `requisition.py:165`; `budget_status` — Budget (ro) `:173`; `budget_remaining` — Left in the budget (ro) `:176`; `budget_over_by` — Over by (ro, only when over) `:181`; `budget_currency_id` (invisible) `:179`; `budget_checked_on` — Budget last read (ro) `:184`; alert div `budget_note` — What the budget says (ro) `:186`. Button "Refresh budget" → `action_refresh_budget` (hidden when filled/closed) | `hiring_views.xml:113-130`; move + button `premium_views.xml:51-60` |
| 3 Hiring team | group "Who is involved": `requested_by_id` — Asked for by `requisition.py:144`; `reporting_manager_id` — Who they would report to `:150`. Group "Who is filling it": `recruiter_id` — Recruiter `:152`; `recruiter_manager_id` — Recruiter's manager `:155`; **`pb_staff_posting` — Who can apply** (pb_hiring_internal, required, default `outside`) `pb_hiring_internal/views/requisition_views.xml:12`, field `pb_hiring_internal/models/requisition.py:73`; `referral_open` — Open to referrals `:218`; `is_confidential` — Confidential `requests_p3.py:347`; `job_id` — The job (ro) `:193`; `jd_current_id` — The advert in use (ro) `:197`; `published` — Advertised (ro) `:226`; `selected_applicant_id` — The one we want (ro, a2 inherit `interview_views.xml:444-446`) `:212` | `hiring_views.xml:131-145`; move `premium_views.xml:54-56` |
| 4 Stages | `step_ids` — Stages, editable list: `sequence` (handle), `name`, `kind`, `owner_id`, `days_expected`, + `stage_id` (inherit `interview_views.xml:451-462`). NOTE: step `notes` (the "discussion focus") is NOT on this list | `hiring_views.xml:151-161` |
| 5 Job descriptions | `jd_ids` list (create=0, delete=0): `version`, `title`, `is_current`, `approved_on`, `state` | `:162-173` |
| 6 Adverts | `posting_ids` (readonly): `platform_id`, `platform_email`, `subject`, `sent_on`, `state` | `:174-185` |
| 7 Referrals | `referral_ids` (readonly): `candidate_name`, `employee_id`, `candidate_email`, `submitted_on`, `state_label` | `:186-196` |
| 8 Anything else | `remarks` — Anything else worth saying `requisition.py:162`; `closing_note` — Why it was closed (ro, only when set) `:229` | `:197-206` |
| 9 Interviews | `interview_ids` (readonly): `start`, `candidate_name`, `round_no`, `kind`, `feedback_in`, `feedback_total`, `state` | `interview_views.xml:428-440` |

Header buttons (`hiring_views.xml:60-84`, all `type="object"` on `pb.hiring.requisition`):

| Button label | Method | Visible when |
|---|---|---|
| Open for candidates | `action_open_role` (`requisition.py:548`) | state == setup |
| Send the request in (confirm dialog) | `action_submit` | request_state not in sent_in/hr_ok/agreed and state != closed |
| Read the budget again | `action_refresh_budget` | not filled/closed |
| Advertise it (confirm) | `action_publish` | state in setup/open, not published, not confidential |
| Mark it filled | `action_mark_filled` | state == open |
| **Close it** | `action_close` | state in setup/open |
| **Open it again** | `action_reopen` | state in closed/filled |
| statusbar `state` | — | setup, open, filled |
| Stat: Candidates (`applicant_count`) | `action_open_candidates` | job_id set |
| Stat: The job | `action_open_job` | job_id set |

Studio-shell RPCs (`premium_records.js`): Save → `env.saveHiringRecord()` = FormController `saveButtonClicked` (:51,111-118); "Post comment" calls `orm.call(kind, "add_editor_comment")` (:98-108) — `add_editor_comment` exists only on `pb.hiring.jd` (`pb_hiring/models/jd.py:81`); NOT VERIFIED whether the comment box renders for requisitions (template `pb_hiring/static/src/xml/premium_records.xml:15-16`).

### 13.2 Details tab (role page) and its three sub-tabs

Sub-tabs: `request` "Request & role", `jd` "Advert & publishing", `offer` "Offer & joining" (`hiring_board.js:1667-1673`). Default sub-tab on a fresh role open = `request` (`hiring_board.js:805`). State key `state.drawerSection` (`:184`). Every press goes through `this.act(verb, payload)` → `orm.call("pb.hiring","act",[verb,payload])`, server dispatch `pb_hiring/models/pb_hiring.py:604-615` (`_act_<verb>`).

Rendered on ALL three sub-tabs:
- Budget strip: `budget_status`/`budget_label`/`budget_note` + "Read it again" → `refresh_budget` (`hiring_board.xml:1043-1055`).
- Footer (`hiring_board.xml:1461-1481`): "Open the record" → `open_requisition` (opens the native form: `pb_hiring.py:751-756`); "The job" → `open_job`; "Open to referrals / Close to referrals" → `toggle_referrals` (`pb_hiring.py:688-700`, applies RF-D6 refusal); "Publish" → `publish`; "Filled" → `mark_filled`.

| Sub-tab | What is shown (field → screen label) | Editable things → verb |
|---|---|---|
| **Request & role** (`hiring_board.xml:1348-1404`) | P3Request block (`hiring_requests_p3.xml:31-128`): request chip/trail (`request_state`, `asked_employee_id`, `last_reminded_on`, `remind_every_days`, `request_saved_on`, `not_approved_reason`, `ask_message`); money (`budget_cost` "Expected (the manager's)" :88 read-only; `budget_confirmed` "Confirmed with Finance" :92; dept remaining; `budget_agreement` "Budget conversation" :104; budget watchers :114); Confidential switch :122-126. Facts grid (read-only, :1348-1374): `role_type` "Why it is needed", `headcount` "How many", `requested_by_id` "Asked for by", `reporting_manager_id` "They would report to", `recruiter_id` "Recruiter", `pb_target_close_date` "Target closing date", `agency_vendor_ids` "Agencies". `requirements` paragraph :1376; `remarks` "Anything else we should know" :1378. Steps list read-only "What the candidate goes through" (`step_ids` name, kind_label, owner) :1386-1400. P4RoleDefaults (`hiring_privacy_p4.xml:141-162`, recruit only). P5Rounds (`hiring_p5.xml:102-124`) | Agree → `request_agree`; Not approved → `request_decline {note}`; Ask a manager / Ask somebody else → opens Ask sheet → `ask_manager`; Remind now → `remind_now`; Their link → `copy_request_link`; Send it in myself → `send_in`; Open for candidates → `open_role` (verbs in `hiring_requests_p3.js:140-188`); confirmed budget → `set_budget {budget_confirmed}` (:174); budget conversation → `set_budget {budget_agreement}` (:179); Confidential → `set_confidential {on}` (:184); budget watchers "Change" → `openWhoDoesWhat`; F2 "Add interview steps" Discussion 1-3 focus (`hiring_f2.xml:240-260`) → `request_steps {focus_1..3}` (`hiring_f2.js:432`) — writes step `notes`; Agencies "Change / Add an agency" → P7 sheet → `p7_agency_add / p7_agency_remove` (`hiring_p7.js:291-297`); share defaults → `role_share_defaults {with, parts}` (`hiring_privacy_p4.js:283-304`) → `default_share_with`/`default_share_parts` (`privacy_p4.py:303-307`); Kind of role → `role_family` (`hiring_p5.js:285-297`) → `scorecard_family` (`scorecards_p5.py:272`); per-round scorecard → `round_scorecard` (`hiring_p5.js:298-313`) |
| **Advert & publishing** (`hiring_board.xml:1407-1459`) | Application form card (`pb_form_id`, :1409-1428); P3Advert versions list (`jd_ids`: version, title, current/final/draft, template, shared_with, comments) `hiring_requests_p3.xml:131-176`; P7Inline "Where it has gone" (`hiring_p7.xml:150-159`); referrals list `referral_ids` read-only :1437-1456 | Form "Change" → `form_copy_to_role` (`hiring_board.js:2081-2085`); Preview link; Edit → `openForms`; "From a template… Start" → `jd_from_template` (`jd_template_id`); "Write one" → JD sheet → `new_jd {sections}` (`hiring_board.js:1000-1012`, server `journey.py:758`); Share → `share_jd`; Make final → `make_final`; Edit → `open_jd`; Republish → `republish` (`hiring_requests_p3.js:220-239`); "Job boards →" → `doAction('pb_hiring.action_job_boards', {pb_role_id})`; "Open Publish to…" → P7 sheet; referral "Open" → `open_applicant` |
| **Offer & joining** (`hiring_board.xml:1063-1345`) | Path chips (journey), background check items, papers (docreq), the offer itself (lines, letter, signing) | `startBgv`, `setBgv`, `startOverride`, `askForDocuments`, `remindDocuments`, `copyDocLink`, `draftOffer`, `submitOffer`, `startSigning`, `rfSendOffer`, `closeOffer` → `close_offer` (`hiring_board.js:1603`), `open_package`, `open_employee`, `open_case`, `p6FromOffer` (handlers `hiring_board.js:1387-1465` and patches). This sub-tab is about the CANDIDATE offer, not role set-up — it has no role field |

Server payload: `get_requisition` base `pb_hiring.py:456-470`, built on `_row` (+ `target_close_date` from `journey.py:713-716`, `agency_names` `facade_p7.py:512`), extended by `facade_p3.py:110`, `facade_p4.py:334`, `facade_p5.py:368`, `facade_p7.py:508`, `forms_p2.py:1433`, `board_p1.py:464`, `pb_hiring_a3.py:201`.

### 13.3 Quick "Open a role" dialog (to be retired)

| Label on screen | Field | Required | Payload → server |
|---|---|---|---|
| What is the role called? * | `title` | yes (client :36 + server `facade_p3.py:287-289`) | trimmed, `[:120]` `facade_p3.py:291` |
| Department * | `department_id` | yes | company = dept company `facade_p3.py:292` |
| Country | `country_id` | no | `facade_p3.py:295-296` |
| How many seats? (1-500) | `headcount` | no (default 1) | clamped 1..500 `facade_p3.py:293` |
| Who recruits it? ("The hiring rule for the country decides") | `recruiter_id` | no; pre-selected to me if I am a recruiter (`hiring_requests_p3.js:28`) | `facade_p3.py:297-298`; empty → country rule assigns at create (`requests_p3.py:378-386`) |
| (silent) | `requested_by_id` | — | current user's employee `facade_p3.py:299-302` |

RPC: `act("new_role", …)` → `pb.hiring._act_new_role` (`facade_p3.py:279-306`), gate `_can_recruit()` else AccessError (:281-284). On success the board reloads and opens the role on its **Board** tab (`hiring_requests_p3.js:50-52`). Entry buttons: `hiring_board.xml:85-87` (header, `data-coach="hi-raise"`) and `:245-247` (empty state "Open the first role").

### 13.4 Team-head "Raise a hiring request" 4-step wizard (`hiring_board.xml:418-446`)

Shown instead of "Open a role" when `state.canRaise` and not `canRecruit` (`hiring_board.xml:88-90`, `:248-250`). Step names `_t("The role"), _t("Responsibilities"), _t("Interview plan"), _t("Budget & review")` (`hiring_board.js:610-612`). State init `startRaise()` `hiring_board.js:891-900`; client validation `validateRequestStep()` :902-911; save `saveRaise()` :975-990 → `act("create", {...form})`; then opens the role page Details/request (`openDrawer`).

| Step | Screen label | Payload key → field | Client-required |
|---|---|---|---|
| 1 The role | Position title | `title` → `title` | yes |
| 1 | Department / function | `department_id` | yes |
| 1 | Country of position | `country_id` | yes |
| 1 | Reason for the position | `role_type` (options `state.roleTypes`) | default new_role |
| 1 | Number of openings | `headcount` | — |
| 1 | City / work location | `location` | — |
| 2 Responsibilities | Reporting manager | `reporting_manager_id` (same-company check `journey.py:724-728`) | yes |
| 2 | Role level / seniority | `role_level` → `pb_role_level` `[:200]` | yes |
| 2 | Define the role | `requirements` | yes, unless JD file |
| 2 | Or attach an existing / sample JD (.pdf/.doc/.docx ≤10 MB) | `jd_file`/`jd_filename` → `pb_jd_file`/`pb_jd_filename` (`journey.py:731-737`) | — |
| 3 Interview plan | Discussion 1-3 · interviewer / Discussion focus | `interviews[i].owner_id`/`focus` → creates `pb.hiring.step` (name "Discussion n", kind interview, `owner_id`, `notes`=focus, stage `discussion_n`) `journey.py:739-748` | all three, yes |
| 3 | Include an assignment after the recruiter review | `assignment` → `pb_assignment` | — |
| 3 | Assignment brief (file) | `assignment_file` → `pb_assignment_file` | — |
| 4 Budget & review | Annual budget for this request | `budget_cost` | yes (>0) |
| 4 | Budget currency | `currency_id` | yes |
| 4 | When should the position be closed? | `target_close_date` → `pb_target_close_date` | yes |

Server: `_act_create` base `pb_hiring.py:618-646` (gate `Requisition._require_raise()`, sets `requested_by_id` = my employee, server-required only title + department, then `req._request_write('writing')`), override `journey.py:718-749`. Base accepts `target_start_date` (:635-636) but the wizard never sends it.

### 13.5 Cross-reference: field → where it is edited

Legend: **E** editable, **R** shown read-only, — absent. Q = quick dialog, D = Details tab (sub-tab), N = native form (step), W = raise wizard (step), M = manager's request page (`/hiring/r/<token>`, NOT being retired; whitelist `requests_p3.py:62-65,754-819`). "Only-one" = editable in exactly one of the three retired surfaces Q/D/N.

| Field — label | Q | D | N | W | M | Only-one of Q/D/N? |
|---|---|---|---|---|---|---|
| `title` — What the role is called | E | — (role header) | E sheet title | E 1 | E | no |
| `department_id` — Which part of the business | E | — (header pill `hiring_board_p1.xml:26`) | E 1 | E 1 | E | no |
| `country_id` — Country | E | — (header `hiring_board_p1.xml:23`) | E 1 | E 1 | E | no |
| `headcount` — How many people | E | R request | E 1 | E 1 | E | no |
| `recruiter_id` — Recruiter | E | R request | E 3 | — | — | no |
| `role_type` — Why it is needed | — | R request | E 1 | E 1 | E | **YES (N)** |
| `location` — Where they would work | — | — | E 1 | E 1 | E | **YES (N)** |
| `target_start_date` — Wanted by | — | — | E 1 | — | — | **YES (N) — and editable NOWHERE else** |
| `pb_plan_id` — From the plan | — | — | R 1 (field `readonly=True`, `pb_plan_hiring/models/plan_hiring.py:36-39`; shown only if set) | — | — | n/a (set only by plan-made requests) |
| `requirements` — What the person needs to be able to do | — | R request | E 1 | E 2 | E | **YES (N)** |
| `pb_target_close_date` — Target position closing date | — | R request | E 1 | E 4 | E | **YES (N)** |
| `pb_role_level` — Role level / seniority | — | — | E 1 | E 2 | E | **YES (N)** |
| `pb_assignment` — Include an assignment | — | — | E 1 | E 3 | — | **YES (N)** |
| `pb_assignment_file` — Assignment attachment | — | — | E 1 | E 3 | — | **YES (N)** |
| `pb_jd_file` — Job description attachment | — | — | E 1 | E 2 | E (file route) | **YES (N)** |
| `budget_cost` — What it is expected to cost | — | R request | E 2 | E 4 | E | **YES (N)** |
| `currency_id` — Currency | — | (in money text) | E 2 (multi-currency group only) | E 4 | E | **YES (N)** |
| `budget_confirmed` — Confirmed budget | — | E request (`set_budget`) | E 2 | — | — | no |
| `budget_agreement` — Budget | — | E request (`set_budget`) | E 2 | — | — | no |
| `budget_status/remaining/over_by/checked_on/note` | — | R all sub-tabs | R 2 | — | — | n/a (computed; refresh in D and N) |
| `request_state` — The request | — | R + presses | R 2 + "Send the request in" | — | — | n/a (system-only writes `requests_p3.py:388-394`) |
| `requested_by_id` — Asked for by | auto | R request | E 3 | auto | — | **YES (N)** |
| `reporting_manager_id` — Who they would report to | — | R request | E 3 | E 2 | E | **YES (N)** |
| `recruiter_manager_id` — Recruiter's manager | — | — | E 3 | — | — | **YES (N), nowhere else** |
| `pb_staff_posting` — Who can apply | — | — | E 3 | — | — | **YES (N)**; also set from the Staff moves tab (comment `pb_hiring_internal/views/requisition_views.xml:3-4`) |
| `referral_open` — Open to referrals | — | E footer (`toggle_referrals`, with RF-D6 check) | E 3 (plain checkbox; no RF-D6 check seen in `requisition.py:453` write — NOT VERIFIED across all overrides) | — | — | no |
| `is_confidential` — Confidential | — | E request (`set_confidential`) | E 3 | — | E | no |
| `job_id`, `jd_current_id`, `published`, `selected_applicant_id` | — | footer "The job"/Publish | R 3 | — | — | n/a |
| `step_ids` — Stages (name/kind/owner/days_expected/stage) | — | R request list | E 4 | creates 3 | — | **YES (N)** for kind, owner, days_expected, order, stage |
| step `notes` (discussion focus) | — | E request (`request_steps`) | — | E 3 | E (focus_1..3) | **YES (D)** |
| per-round scorecard (`round_scorecard`) | — | E request | — | — | — | **YES (D)** |
| `scorecard_family` — Kind of role | — | E request | — | — | — | **YES (D)** |
| `default_share_with` / `default_share_parts` | — | E request | — | — | — | **YES (D)** |
| `agency_vendor_ids` — Agencies helping with this | — | E request (P7 sheet) | — | — | — | **YES (D)** |
| `pb_form_id` — Application form | — | E advert | — | — | — | **YES (D)** |
| `jd_ids` / `jd_template_id` (advert versions, share, final) | — | E advert | R 5 | — | — | **YES (D)** (edit) |
| `posting_ids` — Adverts | — | (P7 panel shows channels) | R 6 | — | — | n/a |
| `referral_ids` — Referrals | — | R advert | R 7 | — | — | n/a |
| `remarks` — Anything else worth saying | — | R request | E 8 | — | E | **YES (N)** |
| `closing_note` — Why it was closed | — | — | R 8 | — | — | n/a (written by `action_close(note)`) |
| `interview_ids` | — | (role Interviews tab) | R 9 | — | — | n/a |
| request asking (`asked_employee_id`, `ask_message`, `remind_every_days`, reminders, link) | — | E request (Ask sheet / Remind / Their link) | — | — | — | **YES (D)** |
| Agree / Not approved (`request_agree`, `request_decline`, `not_approved_reason`) | — | E request | — | — | — | **YES (D)** |
| `pb_visible_stage_ids` — Columns this role shows | — | — (Board tab, verb `role_stages` `board_p1.py:1002`) | — | — | — | not affected |

Actions only on ONE retired surface (must not be lost):
- Native form only: **Close it** (`action_close`), **Open it again** (`action_reopen`), the **chatter**, stat button **Candidates** (`action_open_candidates`). A facade verb `_act_close` exists (`pb_hiring.py:672-678`) but no static board caller was found (grep of `static/src` for `"close"` verbs found only `close_offer`).
- Details only: every request press (Ask, Remind, Their link, Agree, Not approved, Send it in myself), advert versions, publish channels, agencies, application form, share defaults, scorecards, and the entire **Offer & joining** sub-tab (the offer/background check/papers flow — `hiring_board.js:1934` tells users "The offer comes next, from the Details tab").

Create-time side effects every new screen inherits (run on `create`, whatever the door):
- name from sequence; `_require_raise()` unless superuser; budget read (`requisition.py:244-260`).
- recruiter from country rule when empty, and "is yours to recruit" notice (`requests_p3.py:377-386`; told-once `pb_told` RF28).
- visible stage columns from preset/country (`board_p1.py:159-181`, `countries_f2.py:205-212`).
- application form copied from company default (`forms_p2.py:806-826`).
- scorecard family from preset (`scorecards_p5.py:277-286`).
- `opened_on` stamped if created open (`rules_rfit.py:56-65`).
- refused when hiring is paused for the team/job (`pb_org_structure/models/hiring_pause.py:46-62`).
- Send-in checklist (what the role must have before it can be sent in): role name, department, country, why, headcount ≥1, location, reports-to, (level optional), requirements or JD file, budget >0, close-by date, ≥1 interview step (`requests_p3.py:698-744`, `_missing_for_send_in` :746-749).

---

## 14. Menus, actions, entry points

| # | Entry point | What it opens | Where |
|---|---|---|---|
| 1 | Left menu "Hiring" (`pb.sidebar.item` `item_hiring`, icon user-plus, seq 24, section `pb_sidebar.sec_payrun`, groups hiring_user + hr.group_hr_user) | `pb_hiring.action_pb_hiring_hub` (client tag `pb_hiring_hub`); `match_models` includes `pb.hiring.requisition` | `pb_hiring/data/pb_sidebar.xml:19-30` |
| 2 | Sidebar door visibility override (shows Hiring to anyone the board admits; switch `pb_hiring.menu_follows_board`) | — | `pb_hiring/models/sidebar_door.py:38-82` |
| 3 | First screen for hiring-not-payroll users (`home_action_id` = hub) | hub | `pb_hiring/models/sidebar_door.py:93-135` (IrHttp.session_info :110, `_pb_hiring_not_payroll` :125) |
| 4 | Client actions | `action_pb_hiring_board` (tag `pb_hiring_board`) `hiring_views.xml:596-599`; `action_pb_hiring_hub` `:604-607`; `action_pb_hiring_setup` `pb_hiring/data/recruit_p1.xml:39-42` | |
| 5 | Window action on the model | `action_pb_hiring_requisition` "Hiring requests", `view_mode=list,form`, context `{'search_default_live': 1}`, no js_class in the action (form gets it from the view inherit) | `pb_hiring/views/hiring_views.xml:251-264` |
| 6 | ir.ui.menu | pb_hiring defines NO `<menuitem>`; it only HIDES stock recruitment menus (`active=False`) | `pb_hiring/data/recruit_p1.xml:14-37` |
| 7 | Header button "Open a role" (canRecruit) / "Raise a hiring request" (canRaise), `data-coach="hi-raise"` | quick dialog / 4-step wizard | `hiring_board.xml:85-90` |
| 8 | Empty state "Open the first role" / "Raise a hiring request" | same | `hiring_board.xml:245-250` |
| 9 | "Ask a manager for a request" (`data-coach="hi-ask"`) — with no role it CREATES one (title, department, country, headcount) via `_act_new_role` | Ask sheet (`data-coach="hi-askform"` `hiring_requests_p3.xml:209`) → `ask_manager` (`facade_p3.py:308-333`, creation at :314-316); then opens Details/request (`hiring_requests_p3.js:100-126`) | `hiring_board.xml:82-84` |
| 10 | Details sub-tab doors: role-page header pills (department, seats, request chip, confidential → Details/request; publish pill → Details/jd for non-recruiters) | `openRole(id,{tab:'details',section})` | `hiring_board_p1.xml:26-33` |
| 11 | "Next:" box "Agree it" | Details/request | `hiring_board.js:698-701` |
| 12 | "Open the record" (Details footer) | native form via `open_requisition` (act_window, views `[[False,'form']]`) | `hiring_board.xml:1462-1464`; `pb_hiring.py:751-756` |
| 13 | Python doors to the native form: `pb.hiring.jd.action_open_requisition` | form | `pb_hiring/models/jd.py:207-213` |
| 14 | `pb.hiring.offer.action_open_requisition` | form | `pb_hiring/models/offer.py:868-874` |
| 15 | `pb.hiring.bgv.action_open_requisition` | form | `pb_hiring/models/bgv.py:261-267` |
| 16 | `pb.vendor.action_open_hiring` "Roles %s is working on" | list,form domain agency | `pb_hiring/models/vendor_ext.py:76-86` |
| 17 | Deep link context `pb_role_id` (board opens that role on its Board tab) | board/hub | `hiring_board.js:328-330`; `hiring_hub.js:62`; senders `job_boards.js:135`, `hiring_numbers.js:240-242`, P7 "Job boards →" `hiring_p7.xml:153` |
| 18 | Emailed links to the board `/bizapp/action-pb_hiring.action_pb_hiring_board` | board | `hooks_p8.py:352`, `staff_mail_f3.py:218,608`, `automation_p8.py:527`, `joining_p6.py:900` |
| 19 | Other modules → hub: `pb_insights/static/src/js/module_insights.js:14`, `pb_home_hub/static/src/js/team_lens.js:251`, `pb_settings/models/setup_progress.py:75`, `pb_settings/static/src/js/settings_homes.js:41,61` | hub | |

Command palette (`pb_hiring/static/src/js/hiring_palette.js`, registry `pb_hub_palette`):
- `hiring_hub` "Hiring" seq 135 (:183-192); `hiring_board` "Who we are hiring" 3500 (:194-206); `hiring_applicants` 3501; `hiring_offers` 3502; `hiring_roles` "Roles" 3503 (:235-245, keywords "open roles", "vacancies"); `hiring_interviews_tab` 3504; `hiring_jobboards` 3505; `hiring_setup_tab` 3506; **`hiring_requests` "Hiring requests" 3510 → `pb_hiring.action_pb_hiring_requisition`** (:281-289, the raw list → native form); `hiring_jds` 3520 (:291-299).
- No palette row named "Open a role" / "New role" exists (grep of `pb_hiring/static/src/js` for "Open a role"/"New role" found only comments and `startOpenRole`).

PayAI / AI:
- No PayAI ACTION opens or creates a role. `pb_payai_actions/payai/gate.py:279-288` only treats "open a role" as a hiring phrase (not access). Tests: `pb_payai_actions/tests/test_payai_fix_access.py:304,332-348` (learn scenario "Open a role and ask for its request" is a door, not access).
- The AI helper's built-in description of the screens (prompt text) names "Open a role" (five things), "Raise a hiring request", and the role page tabs "Board, Interviews, Details, Activity": `pb_payroll_ai_insights/models/payroll_ai_engine.py:218-219`. Test phrase "How do I raise a hiring request?" → `sc_hiring` `pb_payroll_ai_insights/tests/test_action_envelope.py:279`.
- `pb_hiring_ai` (debrief) only links drafts to a requisition (`pb_hiring_ai/models/debrief.py:117`); no role-creation door.

Learning (`pb_learn`) — these will need to follow the new screen:
- Anchors: `hi-raise` (Open a role / Raise a hiring request button) `pb_learn/static/src/anchors.json:1292-1296`; `hi-wizard` (raise wizard, reserved) `:1363-1368`; `hi-ask` `:1375`; `hi-askform` `:1390`; practice `rep-hi-open` "The practice Open a role dialog: the five things" `:2729`, `rep-hi-openbtn` `:2730`.
- The anchor lint `pb_learn/tests/test_anchor_registry.py:116` (`test_01_product_anchors_exist_in_templates`) fails if a registered `data-coach` disappears from `pb_hiring/static/src/xml/hiring_board.xml` — so `hi-raise`, `hi-wizard` (and `hi-askform` in hiring_requests_p3.xml) must survive or the registry must change in the same commit.
- Content (`pb_learn/static/content/learn_content.json`): intent `raisehire` (key at :9967; blocks say "Hiring › Overview › Open a role. Five things…" ~:9908-9947); scenario `sc_hiring` "Open a role and ask for its request" (:19140, steps with anchor hi-raise ~:19295-19335, screen `hiring_request` :19374-19438); screens `hiringrole` (:23502), `hiring` (:23558), `hiring_request` (:23614, "Open a role in five fields…"), `hub_hiring` (:25297); station `hiring` lesson `L16` "Open a role, and get its request agreed" (:29609-29618, step tip mentions the four-part form); intent with screens "hiring,hiringrole,hiring_request" (:12083).
- Replica engine: `pb_learn/static/src/engine/fixture.js:1838` (practice "Open a role" five things), `:1877` (role page tabs incl. "Details"/"Chi tiết"), `:2584`; `pb_learn/static/src/engine/screens.js:3487-3535` (Open a role + Ask dialogs drawn side by side), `:3565` (`hiringrole`).
- No `pb_learning_hub` / `pb_training_payai` hits for these strings.

Other modules that READ roles (not entry points): `pb_insights/models/module_insights.py:119-129`, `pb_home_hub/models/team_facade.py:205,606`, `pb_hiring_internal` staff portal (`controllers/portal.py:43,85,111`, `models/staff_moves.py:42,122`). `pb_hr_payroll_demand` `action_open_role(s)` refer to `pb.workforce.role`, NOT requisitions (`pb_hr_payroll_demand/models/workforce_demand_plan.py:172-181`).

Scripts that drive the creation verbs (will break if verbs change): `tools/rfit_f4_walk.py:362-363` (`act('create', …)`); tests `pb_hiring/tests/test_requests_p3.py:170` (`_act_new_role`).

---

## 15. Tests and conventions

### 15.1 Tags and run commands
- Every pb_hiring test class is `@tagged('post_install', '-at_install', …)`; extra tags per phase: `recruit_p1` (test_board_p1, test_stages_p1), `recruit_p2` (forms, apply), **`recruit_p3` (`test_requests_p3.py`, incl. `TestOpenARole` :167)**, `recruit_p4`, `recruit_p5`, `recruit_p6`, `recruit_p7`, `recruit_p8`, `nav_p3a`, `recruit_review`, `recruit_connect`, `recruit_boards`, `recruit_catalogue`, `shared_calendar`, `filter_w3`, `pb_journey`, `wdgap_qf4`, `rfit_f1`…`rfit_f4`; several untagged beyond post_install (test_hiring, test_interviews, test_offer, test_tidy_vietnamese, test_p8_hr_leads, test_leave_month_seam, test_wf2p2b_joining, calendar tests). All 34 files are imported in `pb_hiring/tests/__init__.py:1-38`.
- Command line (RFIT F1 handover, the newest stated form): `--addons-path=/tmp/rfit_f1_addons,/odoo/odoo-server/addons -d rfit_f1_clone -u pb_hiring --test-tags … --stop-after-init --http-port=<free>` on a throw-away copy of rize (`docs/handovers/recruit/RFIT_F1_RULES.md:385-395`). Whole module: `--test-tags /pb_hiring` (`RECRUIT_P1_BOARD.md:215`).
- Tag syntax trap: `/pb_hiring:rfit_f3` runs NOTHING (exits 0); use the bare tag `rfit_f3`, or `rfit_f3/pb_hiring:Class.test_x`; read "of N tests" (`RFIT_LEDGER.md:247-248`, RF20).
- `--no-http` with tests fails ("Port 8069 is in use"); always `--http-port=<free>` (RF31, `RFIT_LEDGER.md:429-430`).
- The rehearsal addons dir needs `pb_import_kit` beside `pb_hiring` (icon-registry tests read `../pb_import_kit`) (RC90 `RECRUIT_LEDGER.md:530-531`; RC22 :198-201).
- Known baseline: suite on a fresh rize copy had 25 failed + 3-5 errors of ~604-609, all pre-existing; compare old vs new code on the SAME copy (RF33 `RFIT_LEDGER.md:434-438`, phase log :470-473, :482-484).

### 15.2 Fixtures that make a role
| Fixture | Where | What it gives |
|---|---|---|
| `HiringCase.setUp` + `_requisition(**extra)` | `pb_hiring/tests/test_hiring.py:39-72` | env.company, boss/head employees, dept with manager; `_requisition` = sudo create title/dept/company/requested_by/headcount 2/budget 100/requirements |
| `HiringCase._budget(...)` | `test_hiring.py:74-87` | `pb.budget.line` rows |
| `TestReferrals._open_role()` | `test_hiring.py:305` | an opened role (needs final JD for referrals, RF9) |
| **`P3Case.setUpClass`** (fresh company "P3 Test Company", users recruiter/lead/hr/boss_user/stranger, manager Budi, dept "P3 Sales", country `base.id`, Head-of-HR seat, `_approval_seed_default`) | `pb_hiring/tests/test_requests_p3.py:20-72` | the best base for an Open-a-role test |
| `P3Case._role(**extra)` | `test_requests_p3.py:74-79` | sudo create Territory Manager in P3 company + country |
| `P3Case._complete(req, **extra)` | `test_requests_p3.py:81-93` | fills everything the send-in checklist needs (+ `_save_focus` focus_1) |
| `P3Case._facade(user)` | `test_requests_p3.py:95-96` | `pb.hiring` as user, with company |
| `TestOpenARole` (precedent tests of `_act_new_role`) | `test_requests_p3.py:167-217` | asserts setup/none, stages + form pre-filled; open-for-candidates; confidential; publish-from-setup |
| `RfitCase.setUp` | `pb_hiring/tests/test_rfit_f1.py:21-60` | switches set, journey stages, recruiter login, an OPEN role (`_chain_state_write('open')`, `_on_opened`), candidate |
| `F2Case(P3Case)` | `pb_hiring/tests/test_rfit_f2.py:21` | country-rule set-up |
| `F3Case` | used by `test_rfit_f4.py:27` | — |
| `InterviewCase.setUp` | `pb_hiring/tests/test_interviews.py:38-` | open role + candidate + panel |
| `_src(*parts)` helper (read module source) | `test_hiring.py:33-36` | used by source gates |

Source gates that a new template/JS must pass (they read the files): reserved OWL names banned as `t-as` in hiring_board.xml (`test_hiring.py:549-564`); every `ic(...)` name must be in `pb_import_kit/static/src/js/import_icons.js` (`:566-585`); no "Odoo"/odoo.com in user-visible strings of hiring_board.xml, hiring_views.xml, … (`:587-605`); no bracketed plurals "(s)" (`:608-619`); every hand-built act_window carries `views` (`:621-`). Similar gates in `test_interviews.py:910-960` and `test_forms_p2.py:322-345`. NOTE these gates name specific files — a NEW xml/js file is not covered unless added to them.

### 15.3 i18n
- Files: `pb_hiring/i18n/vi_VN.po` (23,250 lines, 3,722 msgid) and `pb_hiring/i18n/id_ID.po` (3,347 lines, 538 msgid). No `.pot`.
- Screen strings get Vietnamese/Bahasa via `.po` entries. Each entry needs the three comment lines `#. module: pb_hiring`, `#. odoo-javascript` (or `odoo-python`), `#: code:addons/pb_hiring/<path>:<n>` (or `#: model:`/`model_terms:`); enforced by `test_forms_p2.py:346-363` (`test_22_every_po_entry_carries_the_three_lines`, also parses both files with `PoFileReader`). Example entry `vi_VN.po:2023-2027` ("Open a role" → "Mở một vị trí"). RF4: an occurrence line must start `#: code:` — `models/…` starting with "model" was misread and the entry dropped silently (`RFIT_LEDGER.md:161-164`).
- Only rows with `odoo-javascript` and a code occurrence reach the browser (`test_tidy_vietnamese.py:1-48`, `_web()`); that test pins named Settings/Calendar words only (`:88-120`). `test_rfit_f3.py:347-366` pins selection-label and code rows and bans "odoo" in any msgstr.
- JS literals inside template expressions must go through `tr()` (`hiring_board.js:341`, rule 4 `RFIT_LEDGER.md:26-28`); arrays of labels in templates are not extracted — use a `_t` getter (precedent `requestSteps` `hiring_board.js:608-612`).
- DATA translations (not `.po`): `staff_i18n_f3.py` (staff emails, `update_field_translations`, keys `STAFF_ORDER`), `comms_i18n_p8.py` (candidate emails), `form_seed_i18n.py` (`FORM_I18N`, seeded form texts). A language is written only where the record still has the product's English (headers of each file :1-25). Not relevant to new screen labels.
- RECRUIT P4-P8 recruiter screens were "English only" (RC61, RC103, R11) but RFIT rule 4 now requires vi_VN + id_ID for every new user-visible string (`RFIT_LEDGER.md:26-28`).

### 15.4 Migrations and hooks
- Folders: `pb_hiring/migrations/` 19.0.1.0.0, 1.2.0, 2.0.0, 2.1.0, 2.2.0 (pre+post request facet, lang redirect off), 2.3.0, 2.4.0, 2.5.0 (pre offer states), 2.6.0, 2.7.0, 2.8.0 (vi labels), 2.9.0 (nav menu), 2.11.0, 2.23.7, 2.24.0, 2.25.0, 2.26.0, 2.31.0. Manifest is at 19.0.2.31.11 — patch bumps after 2.31.0 had no migration.
- Typical shape: `def migrate(cr, version)`; idempotent; either raw SQL guarded by `IS NULL`/default checks (e.g. `19.0.2.24.0/post-10_rfit_f1.py:1-50`: backfill `opened_on`, init sign-off state, rize-only params) or `env = api.Environment(cr, SUPERUSER_ID, {})` and ORM writes limited to untouched records (`19.0.2.31.0/post-offer-currency.py`). Files named `post-10_<topic>.py` / `pre-10_<topic>.py`. Noupdate records whose meaning changes are rewritten from the data file in a post-migration only where the old words remain (RC41, RC67).
- `pb_hiring/hooks.py`: `post_init_hook` (manifest :359) — install only: lays four default approval routes (requisition, JD, offer, cover) and re-gates the Hiring menu entry via `pb_vendor_access.hooks.ensure_catalogue/ensure_screen_gates`; never fatal; "nothing else is seeded" (`hooks.py:1-60`).
- Assets are listed file by file in `'assets'` (`__manifest__.py:283-…`); board patches are ORDER-SENSITIVE (comments at `:313-315`: registers after board patches, rfit after registers, f2 after rfit).

### 15.5 Rules/gotchas from the two ledgers that a builder of a new pb_hiring screen must know

RFIT_LEDGER (`docs/handovers/recruit/RFIT_LEDGER.md`):
- Rules 1-8 (:17-45): white-label; plain English, one decision per step; design bar + Lucide via `ic()` + Chrome light AND dark + console; vi_VN + id_ID `.po` for every new string (3 comment lines) and `tr()` for template literals; deploy only via `tools/release.sh` after rebase on origin/19.1, read `/opt/deploy-notes.md`; per-tenant policy = `ir.config_parameter` declared in `hiring_common.py:28-70`, defaults `DEFAULTS` (72-134), read via `flag()/number()/text()` — no res.company booleans; DEMO naming; Codex UAT leftovers on rize (requisition 77 etc.) stay. (Rule 5 names worktree `recruit2` — that was the RFIT session's worktree.)
- RF-D3 (:86-91): who may send a request in is deliberate (manager asked, the person it is for, or hiring team); recorded "sent in by X for Y"; mandatory list = location, role type, ≥1 interview step.
- RF-D5 (:94-98): country hand-off notices at send-in.
- RF-D6 (:99-106): referrals open only when open AND final JD AND not confidential/sensitive.
- RF-D11 (:116-117): opening date stamped by any path.
- RF1 (:140-147): never use a context key as a permission/bypass — browsers send any context key.
- RF9 (:179-181): tests that refer someone must make a final JD first.
- RF11 (:210-211): board `act()` follows client actions too (hiring_f2.js patch).
- RF12 (:212-216): `group_ids` on an act_window is not a lock.
- RF13 (:217-220): the department head may send in and write interview steps; "stranger refused" tests must use a login that is none of requester/asked/dept head.
- RF16 (:227-229): visibility-policy rows in ONE create call (each triggers a link expiry).
- RF20, RF31 (:247-248, :429-430): test-tag syntax and http port.
- RF21 (:249-253): access tests on x2many must clear the cache; prove a fix against the real previous file.
- RF22/RF29 (:254-260, :421-424): any staff email must go through the `STAFF_KEYS` catalogue.
- RF27 (:278-281): never a local named `user`/`uid`/`context` in a function that calls `_()`.
- RF28 (:414-420): role notices are told once (`pb_told`); creating via a new door must not re-notify.
- RF10, RF19, RF30, RF32, RF35, RF37, RF39: rehearsal hygiene (a release kills every odoo-bin incl. test runs; park crons after restore and after each run; write exit marker to own file; re-dump after another release; drop filestore too; signal cache after shell param writes).

RECRUIT_LEDGER (`docs/handovers/recruit/RECRUIT_LEDGER.md`):
- Inherited rules (:14-23) and design bar (:25-34): zero dead-ends, every state designed, keyboard + bulk, legacy surfaces touched get upgraded.
- RC-D1 (:38-41) only recruiters/talent lead move candidates; RC-D5 (:55-57) the ONE hard gate is "no offer without an agreed request"; RC-D6 (:58-62) one requisition = one role, a role exists with request_state none/asked/sent in/agreed; RC-D2/RC-D8 vocabulary ("Talent lead", "Recruiter review").
- RC1 (:119-122) `togglePanel` defined twice in hiring_board.js; RC7 (:140-141) unknown `ic()` name draws a tick; RC13 (:161-162) any act_window dict returned to `doAction` must carry `'views': [[False,'form']]`; RC14 (:163-165) asset purge + version bump + orm_signaling_assets.
- RC16 (:176-181) every board read for someone without hiring groups needs its own sudo/probe; RC48 (:312-315) engine reads as system; RC54-RC56 (:342-354) budget fields carry NO field `groups` (line managers write `budget_cost` in the raise wizard / request page) — mask in payloads (`_mask_money_row`) instead; RC57 (:355-357) `requested_by_user_id` stored compute.
- RC19 (:188-190) Esc: listen with `{capture:true}`; RC20 (:191-194) Enter+blur double save; RC32 (:241-246) no statements inside OWL handlers (use a method), owlcheck recipe; RC65 (:403-406) OWL templates see no `String/Number/parseInt/JSON`.
- RC42 (:285-289) `request_state` is system-only write (no context flag accepted).
- RC44 (:294-296) a test company gets `hr_lead` automatically — re-point, don't create a second.
- RC45 (:297-302) payobook company 5 and rize hiring request = "No approval needed" → send-in = agreed.
- RC47 (:305-311) three P1/P2 tests fail on payobook data; baseline on a rize copy.
- RC49 (:316-318) QWeb/mail templates call no private method.
- RC71 (:443-446) `res.company.country_id` not stored — use the explicit market domain.
- RC85 (:511-516) `agency_vendor_id` is a compute over `agency_vendor_ids`; m2m reads filter by the reader's access.
- RC89 (:527-529) re-run the full suite after any walk fix.
- RC98 (:568-570) `.pbim-modal` resets tokens to light — dialogs inside `.pbhr` must include the `pbhr-dark-tokens` mixin.
- RC22/RC23/RC24/RC50/RC59 (:198-208, :319-324, :364-368) clone/rehearsal recipes; RC27/RC60/RC102 Chrome MCP profile may be locked (use headless or Claude-in-Chrome).
- Palette blocks: RECRUIT ⌘K block 4000-4099 (`:115`); rows used 4000 (setup, RC28), 4010 (forms, RC40), 4020 (Resume bank, RC61).

Release/deploy facts for pb_hiring:
- Installed on FIVE databases: payobook, payobook_template, p0clone, rize, sudima (sudima "Hiring installed, empty") — `RFIT_LEDGER.md:36,63`; every RFIT release went to all five (phase log :329-488, last F4b pb_hiring 19.0.2.29.0, `RESULT OK`). Never abm (`:36`; RC68/RC70 abm crons off, :421-442).
- Tier used for pb_hiring releases with stored fields/migrations: `risky`, e.g. `WHO=ClaudeRFIT tools/release.sh risky pb_hiring pb_hiring` (`RFIT_F1_RULES.md:398-400`), nightly backups, ~150-170 s down.
- rize: the only hiring user is debalina@rize.farm (653); hiring request bound to "No approval needed"; outgoing mail OFF on purpose; signoff_advisory=1, note_sharing=0 (`RFIT_LEDGER.md:49-58, :337-338`). payobook demo roles/logins: demo.talentlead / demo.recruiter / demo.hiringmanager (`RECRUIT_LEDGER.md:108-114`).

---

## 16. Surprises — contradictions of the "already known" list, and things that will bite

### 16.1 Corrections to the "already known" list

| Claimed | Actually |
|---|---|
| Native nine-step form is `js_class="pb_hire_record"` at `views/hiring_views.xml:54` | The base form `view_pb_hiring_requisition_form` (`views/hiring_views.xml:54-212`) has **no** `js_class`; the inherit `premium_request` (`views/premium_views.xml:31-61`, priority 95) adds it and moves groups into 3 new pages; an Interviews page comes from `views/interview_views.xml:423-449`. |
| Leave policies module | Confirmed `pb_leave_setup` (facade `pb.leave.policy.studio`). |
| `pb.hiring.jd.template` lives with `jd.py` | It is declared in `models/requests_p3.py:110-147`; `jd.py` holds `pb.hiring.jd`. |
| Stage preset auto-matched by department+country | 5 levels: country rule's "Stage set" first (`countries_f2.py:205-211`), then dept+country, dept, country, Standard (`board_p1.py:122-143,168-180`). Matched **once, at create**. `scorecard_family` is copied from `_match` (ignores the country Stage set) — inconsistent (`scorecards_p5.py:277-286`). |
| `pb.hiring.step` = per-role rounds list | Yes, but it is a free list (`_description='Hiring stage'`), NOT kept in step with the visible stages; it may point at a hidden stage, and a visible round column may have no step (`requisition.py:42-83`; `scorecards_p5.py:306-331`). |
| `_offer_block_reason` | In `requests_p3.py:1296-1319`; advisory override `signoff_advisory.py:438-441`. |
| Details tab sub-tabs | Three: `request` "Request & role", `jd` "Advert & publishing", `offer` "Offer & joining" (`hiring_board.js:1667-1673`). The `offer` sub-tab is the whole candidate offer/check/papers flow — it is not role set-up and needs a new home before Details can go. |
| `pb_plan_id` editable on the native form (agent draft) | Field is `readonly=True` (`pb_plan_hiring/models/plan_hiring.py:36-39`); only plan-made requests set it. |

### 16.2 Things that will bite the build

1. **Ten steps breaks the standard.** `GUIDED_STUDIO_STANDARD.md:73`: "5 to 8 steps. More than 8 means the thing is two things: split it." Needs an owner ruling (or e.g. fold Interviews into Stages, After-the-offer into Check).
2. **There is no per-role stage order, name, or role-only stage.** A role stores only a SET (`pb_visible_stage_ids`); order is the global `sequence` (`board_p1.py:192-199`); rename and reorder are company-wide (`board_p1.py:1110-1146`); "add a stage" creates a company-wide stage (cap 12 `own_N` keys, `stage_add.py:33,87-90`) and pushes it onto every role/preset showing the previous stage. Step 4's "reorder / add for this role only" needs new data (e.g. per-role sequence) AND every reader of `_pb_board_stages` / `pb_visible_stage_ids` (board, Advance `journey.py:436-443`, registers `registers_p9.py:139,269,290-321`, filters `filters_w3.py:744`, rounds) must honour it.
3. **Interview rounds are a hard-coded tuple** `ROUND_KEYS = ('phone','discussion_1','discussion_2','discussion_3')` (`hiring_common.py:347`). No stage field marks "interview stage"; a company-added stage can never be a round in `_pb_rounds`. Step 5 "per interview stage" needs a definition of which stages are interview stages.
4. **Named stage templates half-exist and cannot be created from the screen**: a preset with no dept and no country is never returned by `_match` and is reachable only as a country "Stage set"; `preset_save` without `id` refuses "Pick a department, a country, or both." (`board_p1.py:1165-1166`); duplicate (company, dept, country) refused (`:1168-1171`); no preset rename UI. "Save as new template" needs a new verb.
5. **Gates: the person who opens a role (Recruiter) cannot do steps 4, 5 (scorecards/kind of role) or 7 today.** `role_stages`, presets, `role_family`, `round_scorecard`, `form_copy_to_role` and every form-editor verb are `_require_write` = Talent lead / Head of hiring only (`board_p1.py:1005`; `facade_p5.py:385-411`; `forms_p2.py:1237-1299`). Owner decision needed: widen for the role's own recruiter, or show those steps read-only to recruiters.
6. **No home for default interviewers / format / length.** Grep-confirmed none on role, step, preset or stage. Only `pb.hiring.step.owner_id` (ONE `res.users`), while panels are `hr.employee` (`interview.py:113-115`). Length = company param 45 min; mode default `in_person`; the booking link has its own mode list default `video` and books without a step (`booking.py:32-41,61-67,174-178`). `schedule()` already takes `step_id` (`interview.py:455-456`) — natural seam is new fields on `pb.hiring.step` + the schedule sheet pre-fill (`hiring_board.js:1119-1153`, `hiring_p5.js:222-277`).
7. **Nothing "after the offer" is per role.** Letter = picked at offer creation by country NAME substring in the template name (`offer.py:367-389`); signer from country rule; cost profile system-admin only (`ir.model.access.csv:181-182`); background checks, documents and pre-joining lists are per COMPANY; the market's signed-documents set is a hard-coded constant (`hiring_common.py:465-470`). Step 9 is either read-only "what will happen" or needs new per-role overrides.
8. **The first save of a studio creates a LIVE role.** No draft flag: the role shows on the board/home as "Being set up" at once, and create side effects fire then (§1.3): country-rule recruiter assignment + **"a role is yours to recruit" email/to-do to the recruiter and lead** (`requests_p3.py:377-386,421-432`, `requisition.py:793-853`), form copy, stage fill, family, budget read; and `pb_org_structure` **refuses the create when hiring is paused** for the team/job (`pb_org_structure/models/hiring_pause.py:46-61`). Pass `recruiter_id` (even the creator) to avoid the notice firing mid-setup; or design the studio to create at the end (Add-employee "nothing until Send" model).
9. **`title` and `department_id` are required** (`requisition.py:120-132`) — a create-then-edit studio must collect both on step 1 before the first save.
10. **`state` and `request_state` are not writable**: create silently drops `state` (chain mixin `biz_approval_mixin.py:111-116`); writing `state` raises (`:118-123`); writing `request_state` raises unless superuser (`requests_p3.py:392-395`). Open via `_open_for_candidates()`; request via `_request_write()`/send-in.
11. **Model button methods have no group gates** (`action_open_role`, `action_close`, `action_reopen`, `action_mark_filled`, `action_publish` — `requisition.py:548-598,895`). Gates live only in the `pb.hiring` facade (`pb_hiring.py:663-705`). A new facade must gate every verb itself.
12. **Advert body has no save verb.** The body is edited only in the native `pb.hiring.jd` form via `open_jd` (`pb_hiring.py:758`); `new_jd` with sections builds HTML (`journey.py:751+`); `jd_current_id` is written only by `_become_current` (`jd.py:177-180`). Step 6 needs a new "save advert text" verb (+ make final).
13. **Fields with no other editor once the native form goes** (from §13.5): `target_start_date` "Wanted by", `recruiter_manager_id`, `pb_staff_posting` (also Staff moves tab), and native-only edits of `role_type`, `location`, `requirements`, `pb_role_level`, `pb_assignment(_file)`, `pb_jd_file`, `budget_cost`, `currency_id`, `reporting_manager_id`, `requested_by_id`, `remarks`, step kind/owner/days/stage/order. Actions only there: **Close it**, **Open it again**, chatter, Candidates stat button (`hiring_views.xml:60-97`). Details-only: agencies, kind of role, round scorecards, share defaults, application form, advert versions, request presses, the Offer & joining flow.
14. **Cross-module fields**: `pb_staff_posting` (pb_hiring_internal), `pb_plan_id` (pb_plan_hiring) and the hiring pause (pb_org_structure) all depend on `pb_hiring`, so a studio inside `pb_hiring` cannot reference them directly — use `'field' in Model._fields` probes or extend the facade from those modules. Same for `pb_new_hire` (depends on `pb_hiring`, `pb_new_hire/__manifest__.py:84`): borrow patterns, never import.
15. **Strings that name the retired screens**: `_offer_block_reason` sentences ("Remind them from the role's Details tab", `requests_p3.py:1308-1319`), `_ensure_advert` timeline note ("Change it on the role's Details tab — Advert & publishing", `:506-509`), the "Open for candidates" note texts, the PayAI helper prompt (`pb_payroll_ai_insights/models/payroll_ai_engine.py:218-219`), and pb_learn content/anchors (§14). The anchor lint `pb_learn/tests/test_anchor_registry.py:116` FAILS if `data-coach="hi-raise"` / `hi-wizard` disappear from `hiring_board.xml` (and `hi-askform` from `hiring_requests_p3.xml`).
16. **"Ask a manager" with no role is a second create door** — it calls `_act_new_role` (`facade_p3.py:314-316`). Retiring the quick dialog does not remove role creation from the Ask sheet.
17. **Security oddities**: confidential roles are visible to every Recruiter (`rule_requisition_all` `[(1,'=',1)]`, `security/pb_hiring_security.xml:250`); record rules are `noupdate` (`:80-407`); `_act_new_jd` without sections has no recruiter gate (`pb_hiring.py:717`); `_act_jd_from_template` never checks the template's company (`facade_p3.py:421-435`); `docusign.action_prepare_esign` does not call `super()` so the Documenso path is dead (`docusign.py:106`); writing `referral_open` directly skips the RF-D6 check (only `_act_toggle_referrals` enforces it).
18. **Shell traps** (details §12): `useGuidedStudio` must run in the client-action root (reads `props.action`); `studio.state.saved` starts `"saved"` (new record must set `"unsaved"`); no built-in primary on the last step; `studio.ask` does not catch; refusal `step` is an integer in Leave policies and a key in Add employee — pick one; never restyle `pbgs-` classes (`premium_records.scss:13-37` already does — do not copy); `linkedin_job_slots.xml:5` puts `t-key` on the shell (remounts per step) — do not copy.
19. **Source gates name files**: the "no Odoo", icon, plural and act_window `views` gates in `tests/test_hiring.py:549-621`, `test_interviews.py:910-960`, `test_forms_p2.py:322-363` list specific files — a NEW xml/js file is unchecked unless added to them. The `.po` 3-comment-line test (`test_forms_p2.py:346-363`) does cover both whole `.po` files.
20. **Quick dialog country list is every `res.country`** (`journey.py:695`), not the markets in the country table — a studio should offer the countries in `pb.hiring.country.rule` first.
21. **pb_hiring is installed on five databases** (payobook, payobook_template, p0clone, rize, sudima); rize has signoff_advisory=1, hiring route "No approval needed", outgoing mail off; releases of pb_hiring with stored fields go `risky` via `tools/release.sh` (`RFIT_LEDGER.md:36,49-63`; `RFIT_F1_RULES.md:398-400`). Never abm.
