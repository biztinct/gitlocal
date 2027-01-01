# SELFSERVE S2 — verified facts (do not work these out again)

Read from source at `f230d8a11` (stage 1 as released) on 1 January 2027. `cs/` = `pb_client_setup/`.
No database was queried for this file; counts come from the XML. If a line number has moved, search
for the name.

## 1. Commercial plans (`pb_tenants`)

1.1 `pb.plan` is a model with records, not a selection (`pb_tenants/models/plan.py:28`). `name` is
`translate=True` (:32). `code` is required, unique and "never shown to a customer" (:35-37, :74).

| Plan today | XML id, line in `pb_tenants/data/pb_plan.xml` | `code` |
|---|---|---|
| Starter | `plan_starter` :18 | `starter` |
| Growth | `plan_growth` :32 | `growth` |
| Enterprise | `plan_enterprise` :56 | `enterprise` |

1.2 The data block is `noupdate="1"` (:16): editing the XML does not rename records that exist.
1.3 Prices and limits in that file are placeholders ("OWNER TO CONFIRM", :4-8). Do not touch them.
1.4 Other places: `pb_tenants/static/src/xml/tenants.xml:3109` (`placeholder="Growth"`, a label);
test names and fixtures in `pb_tenants/tests/test_billing_rules.py` and `test_billing.py`. No entry
for the three names in `pb_tenants/i18n/vi_VN.po`. Nothing in `pb_website` / `biztinct_website`.
"Starter" in `pb_blueprint` and `growth` in `pb_voice` / `pb_hiring*` are other things.
1.5 No code compares the plan code or name. Code uses `plan_id` and `plan.name`.
`plan_save` derives `code` from the name only on create (`pb_tenants/models/billing_service.py:1403-1409`).
Invoices keep a `plan_name` snapshot (`pb_tenants/models/billing.py:89-92`): history, leave it.
1.6 **How a tenant database knows its plan**: only the display NAME, in the parameter
`pb_tenancy.plan_name` (constants `pb_tenants/models/billing_rules.py:97`,
`pb_tenancy/models/standing.py:38`). Written at provisioning (`pb_tenants/models/service.py:957-962`)
and later by `_push_access` (`billing_service.py:737-747`), called from `tenant_set_plan` (:807) and
from `plan_save` for each serving customer (:1412-1416). Read by `plan_name()` (`standing.py:233`).
No plan code is pushed. `pb_tenants` is never installed on a tenant (`standing.py:14-16`).
`pb_client_setup` does not read the parameter today.

## 2. Review and apply (`pb_client_setup`)

2.1 Call chain: `change_review(token, action, answer_id, value)` (`cs/models/review.py:1315`, called
from `cs/static/src/review.js:416`; actions `update`, `apply`, `undo`, `accept`, `reject`,
`send_back`, `todo`, `resolve_people`, `rematch_people`, :1386-1472) → `_apply_answer` (:1510) →
`_apply_pack` (:1567) → `Pack.apply` (`cs/models/packs.py:447`) → `_save`. Undo: `_undo_pack`
(`review.py:1602`).
2.2 Separate routes: WS-19 staff roles are applied by approval of a `pb.access.request`
(`review.py:1673-1709`; `setting_adapters.py:413-414`). Start pack master data:
`start_pack_action` (`cs/models/start_pack.py:283`).
2.3 Guards today, in order:

| Guard | Where |
|---|---|
| Share users and non-internal users refused | `review.py:126-127` |
| Changing needs `base.group_system`; managers and the analyst may only view or `send_back` | `review.py:129-133` |
| Live site refused, plan locked | `review.py:134-137` |
| Non-`send_back` actions need `base.group_system` again | `review.py:1384-1385` |
| `Pack.apply`: current company, not share, `base.group_system`, not live | `packs.py:448-451` |
| `SetupValues.review_access` repeats share and system checks | `setup_packs.py:110-112` |
| Per-pack `save_access` / `review_access` (e.g. approval publish rights) | `approval_route.py:646-656` |
| Client contacts have no non-sudo writes | `access.py:30-37` |
| Route allowlist for contacts; no review or apply route in it | `access.py:46-61` |

2.4 A user is a client contact when they are in `group_cs_client`, are `share`, and have a
`pb.cs.contact` (`_answer_actor`, `answers.py:333-347`). One user cannot be both client and staff
(`access.py:14-18`). Managers: `plan.py:170-174`.
2.5 States. Answer: open, answered, talk, passed, skipped (`answers.py:22`). Requirement
`decision`: accepted, rejected, updated, pending (`review.py:42,1106,1530`); `todo`: new, planned,
done (:55). Review row `kind`: `ask`, `updated`, `rejected`, `pending`, `manual`, `todo`, `draft`,
`set` (:1102-1120), `start_pack` (:500), `unavailable` (:580). "Client has not checked":
`_awaiting_confirmation` (`answers.py:211`), enforced by `_confirmation_block` (`review.py:1503`).
2.6 Ticks: `Pack.confirmation()` returns `[{code, message}]`; the accepted codes must equal the
offered codes exactly (`review.py:1431-1438`); packs raise if one is missing (e.g. `packs.py:507`).
Refusals: `blocked()` (`packs.py:110`), `save_access()` (:162).
2.7 **No pack declares what it touches.** Nearest attributes: `private_current` (`packs.py:96`),
`own_rights` (`setup_packs.py:72`), `shared` (:74). Some packs change every company in the
database; their tick text says so (`pay_packs.py:209`, `time_packs.py:797`, `claim_packs.py:479`,
`setup_packs.py:252-256`).
2.8 130 of the 278 visible questions have a pack. The other 148 write no setting: apart from WS-19
they become `manual` or `todo` rows (`review.py:1110-1113`).
2.9 `pb.cs.plan` is the only per-company set-up record, `unique(company_id)` (`plan.py:150,158`).
`_is_live()` = `bool(get_param('pb_settings.live'))` (`plan.py:205-206`): it covers the database.

2.10 Packs behind visible questions, with a first reading of what applying them touches (a reading
of target models and tick text, NOT a code flag — task 4 turns it into one; challenge it):

| Touches | Packs (question) |
|---|---|
| Approval routes | `approval_route` (57 AP questions; `approval_route.py:100`), `leave_approval` AP-27 (`packs.py:1575`), `approval_holders` AR-03 (`approval_people.py:161`), `approval_cover` AR-04 (:518), `leave_extra_checks` LV-15 (`leave_packs.py:1001`) |
| Who can see what | `people_scope` CO-09 (`people_packs.py:472`), `payai_actions` WS-16 (`setup_packs.py:292`), `budget_people` HI-13 (`setup_packs.py:815`), `hiring_people` HI-01 (`hiring_packs.py:43`) |
| Pay | `payday` PY-02 (`packs.py:689`), `pay_closing_day` PY-03 (`pay_packs.py:9`), `pay_month_dates` PY-04 (`pay_rows.py:456`), `tax_year_start` PY-19 (:287), `normal_days` AT-06 (:348), `pay_change_alert` PY-12 (`pay_packs.py:148`), `other_name_account` OP-16 (:224), `hours_for_pay` AT-05 (`time_packs.py:922`), `overtime_rules` WF-13 (`overtime_rules.py:16`), `rule_rates` WF-11 (`time_packs.py:472`), `rule_night` WF-10 (:443), `ot_limits` WF-12 (:654), `late` WF-07 (`packs.py:1279`), `late_groups` WF-08 (`roster_people.py:464`), `rule_clock_window` WF-09 (`time_packs.py:254`), `rule_shifts` WF-06 (:494), `self_service_time` WF-24 (:897), `leave_pay` LV-13 (`leave_packs.py:699`), `claim_payment` EX-07 (`claim_packs.py:196`), `claim_over_limit` EX-03 (:186), `claim_year_limits` EX-02 (:537), `cost_centres` PE-04 (`people_packs.py:437`) |
| Unsure (treat as "our team" until read) | `sheet_details` IN-07 (`setup_packs.py:375`) |
| Everyday | `company_details` CO-01..04, `joiner_note` PE-15, `job_levels` PE-03, `shifts` WF-01, `work_weeks` WF-02, `repeating_roster` WF-03, `shift_cover` WF-26, `schedule_budget` OP-13, `days_off` WF-05, `week_people` WF-04, `clock_extra_hours` WF-20, `clock_handling` WF-23, `workforce_menu` WF-30, `leave_starters` LV-01, `leave_kinds` LV-02, `leave_hr_only` LV-03, `leave_unit` LV-04, `leave_allowance` LV-05, `leave_service_steps` LV-07, `leave_limits` LV-08, `leave_past_dates` LV-10, `leave_document` LV-11, `trip_cost_types` EX-05, `joining_list` HI-16, `ask_hr_owner` CM-03, `policy_questions` WS-17, `course_reminders` LE-09, `certificate_reminders` LE-10, `course_limit` LE-11, `course_feedback` LE-12, `training_reports` LE-13, `learning_guide` LE-16, `country_courses` LE-01, `agency_wait` OP-07, `joining_papers` OP-05, `review_scores` TA-05, `review_date` TA-06, `interview_rules` OP-02 |
| Never applied by a pack | `site_brand` CO-05 (always `manual`, `review.py:1108`), WS-19 staff roles (2.2) |

## 3. Questions and the plan

3.1 `pb.cs.question` (`cs/models/plan.py:31-59`): `area_id`, `name`, `example`, `detail`,
`answer_hint` (lines = table columns), `sequence`, `active`, `shape` (choice, list, rules, path,
file, words), `adapter_key` (links to a pack), `hidden_from_client`, `retired_into`, `bank_key`
(unique, e.g. `AP-11`), `band` (files, usual, own, later; default own), `fill_source`, `editor`
(shifts, late, payday), `process_key`, `applies_to_id`.
3.2 `pb.cs.plan` (:145-158): `company_id`, `mode` (client / analyst), `analyst_id`,
`notified_analyst_id`, `main_contact_id`, `contact_ids`, `area_ids`, `omitted_ids` (m2m,
"Questions left out"). `pb.cs.plan.area` (:124-134): `plan_id`, `area_id`, `enabled`,
`review_round`, `owner_id`. There is no per-question plan line, only `omitted_ids`.
3.3 What is shown: `_in_plan` drops retired, hidden, unconnected-process questions and paths whose
topic is off (:86-91); `_plan_questions` = enabled topics minus `omitted_ids`
(`answers.py:384-387`); unavailable apps and missing prerequisites drop out (`answers.py:375-401`).
Fixed topics cannot be switched off (`plan.py:139`). Topic defaults: `fixed`,
`selected_by_default` (`plan.py:27-28`, used at :200-201; data `cs/data/areas.xml`).
3.4 Counts: 353 records, 278 visible, 42 hidden from client, 33 retired.

| Band | All | Visible |
|---|---|---|
| files | 45 | 43 |
| usual | 179 | 149 |
| own | 21 | 17 |
| later | 108 | 69 |

| Topic (XML id) | Visible | files | usual | own | later |
|---|---|---|---|---|---|
| Your workspace (`area_plat`, fixed) | 29 | 8 | 6 | 1 | 14 |
| Company and look (`area_co`, fixed) | 10 | 4 | 3 | 0 | 3 |
| People and jobs (`area_ppl`, fixed) | 28 | 8 | 8 | 1 | 11 |
| Payroll (`area_pay`) | 34 | 10 | 12 | 4 | 8 |
| Shifts and attendance (`area_time`) | 31 | 9 | 13 | 3 | 6 |
| Time off (`area_leave`) | 15 | 2 | 11 | 1 | 1 |
| Claims and travel (`area_claims`) | 7 | 0 | 4 | 2 | 1 |
| Hiring (`area_hire`) | 23 | 0 | 15 | 2 | 6 |
| Reviews and goals (`area_talent`) | 10 | 0 | 6 | 1 | 3 |
| Learning (`area_learn`) | 19 | 1 | 11 | 1 | 6 |
| Connected systems and reports (`area_connected`) | 10 | 0 | 2 | 1 | 7 |
| Who approves what (`area_approvals`) | 62 | 1 | 58 | 0 | 3 |

3.5 Visible `usual` questions by shape: path 58 (all pack `approval_route`), rules 44 (22 pack, 22
plain), list 26 (9 pack, 17 plain), choice 17 (12 pack, 5 plain), words 2 (1 pack, 1 plain), file 2
(plain). Yes/no and number are not shapes; they sit inside choice, words or pack fields.
3.6 **No default or suggested answer exists on a question.** Nearest things: a `usual` flag on
choices that every producer sets `False` (`question_editor.py:41`, `packs.py:715`,
`time_packs.py:108`, `pay_packs.py:265`, `setup_packs.py:196`, `claim_packs.py:143`; the template
shows "Usual" when true, `cs/views/answers.xml:292`); `example` (prose); `prefill(company)` (base
returns `{}`, `packs.py:391`; overrides in `approval_route.py:242`, `company_packs.py:203`,
`hiring_packs.py:270`, `overtime_rules.py:126`, `packs.py:870`, `pay_rows.py:194,662`);
`pay_rows.suggestions` (:563); `_known_values` (display text of current settings for 7–8
questions, `ongoing.py:34-64`, comment "Never treat a default as an instruction").
3.7 Plain value shapes (`question_editor.py:69-122`): choice `{choice, words}` (keys from `CHOICES`
:9-19, else yes/no :40); words `{words}`; file `{}`; list and rules `{rows:[{"0":…}]}`. Packs use
their own `fields` (`packs.py:92`).
3.8 `selfserve_question_bands.json` is read only by `check_question_bands.py`; not at runtime.

## 4. Administrator's Plan page (`cs/static/src/plan.js`, `plan.xml`, `cs/models/plan.py`)

`read_plan` (`plan.py:258`) loads; `change_plan(action, …)` (:308) handles `include_area`,
`include_question` (edits `omitted_ids`, :327-331), `mode`, `analyst`, `contact`, `main`, `assign`,
`remind`, `review_area`; `send_invitations` (:357); `download_questions` / `import_questions`
(`workbook.py:217,386`; the workbook carries questions and answers, not the selection). Viewers
get a read-only topic list (:260-266). `change_plan` calls `_admin_plan()` without `edit=True`, so
it also works on live sites. There is no template, preset or saved set of questions.

## 5. Stage 1 leftovers that task 1 closes (from `SELFSERVE_PROGRAM.md` section 7)

1. A pending file that turns to "problems" after an Undo can keep ids of removed departments in
   its unchecked late-rules answer (`start_fill.py:246`, reached from `start_pack.py:272`).
2. A failure while deleting holiday lines at Undo is reported as "A record is still in use", not
   as timesheets (`start_changes.py`, holiday block in `undo_people`).
3. No test uses an old-format Undo log; the restore after Undo is all-or-nothing when the earlier
   file now has problems; a restored late-rules answer can be wrong if a department was moved;
   more than ten own columns added to our template show raw keys on the matching screen.

Closed by Claude on the server clone, 1 Jan 2027: the server's
`_generate_public_time_off_timesheets(self, employees)` has the same signature as the local base;
`TestStartPack` + `TestStartFill` pass 104/104 on the server's base.

## 6. Traps that cost rounds in stage 1 (read `CLIENTSETUP_LEDGER.md` SS-L1…SS-L13 too)

- The builder's sandbox has no database and no browser. Claude runs every test. Write tests anyway
  and say which you could not run.
- `hr.contract.type` has no `code` on every base; a language can be empty on a user; never rely on
  a field you did not find in this checkout.
- A step that is "nice to have" after a write runs in its own savepoint (`optional_step`) and never
  cancels the main action.
- The screen must show the new state after every action WITHOUT a reload (counts, buttons, status
  labels). Stage 1 needed a send-back for this.
- Plurals: "1 person", "2 people". Never "1 people".
- Translations: right reference comment and exact source string, or the entry silently fails.
