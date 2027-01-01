# SELFSERVE S1 — verified facts (do not work these out again)

Read at origin/19.1 `18b178518` on 1 January 2027 by three read-only studies. Paths without a
module are under `pb_client_setup/`. Line numbers can drift by a few lines: the list fix
`43cc63859` added 36 lines near `static/src/answers_page.js:1253`. "UNVERIFIED" items were not
confirmed in code: check them before relying on them and say what you found in the report.

## 1. Questions and plan

1.1 `pb.cs.question`: `models/plan.py:22-61`, `_order='sequence, id'`. Fields: `area_id`, `name`,
`example`, `detail`, `answer_hint` (all four translated), `sequence`, `active`, `shape`
(choice/list/rules/path/file/words), `adapter_key`, `hidden_from_client`, `retired_into`,
`bank_key` (unique), `editor` (shifts/late/payday), `process_key`, `applies_to_id`.
`_in_plan` (:55-61) drops retired, hidden, unconnected-process and disabled-`applies_to_id`
questions. `_pack()` is `models/question_editor.py:30`.
1.2 Question records: `data/questions.xml` (190) and `data/more_questions.xml` (163), plain
`<odoo>` (no `noupdate`): they reload on every upgrade. Local wording edits are protected by
`question_wording.py:16-27` (`refresh_wording`) with `migrations/question_wording.json` and
pre/post-migrate snapshots (`migrations/19.0.17.1.9/`, `19.0.18.2.6/`, `19.0.18.0.0/`).
1.3 `pb.cs.plan`: `models/plan.py:115-137`, one per company (:128). `area_ids`
(`pb.cs.plan.area`: `enabled`, `owner_id`, `review_round`, :94-112), `omitted_ids` (:127), `mode`
(client/analyst), `analyst_id`, `main_contact_id`, `contact_ids`.
`_admin_plan(edit=False)` (:146-172): `base.group_system` or the Manager group; `edit=True`
refuses when live. `_is_live()` (:174-176) = `bool(get_param('pb_settings.live'))`, database-wide
(key set in `pb_settings/models/setup_progress.py:50,368`).
1.4 Counts for the welcome page: `_topics` (`models/plan.py:183-216`). The step bar: `_journey`
(:239-257), rendered by `views/requirements.xml:2-10` and `static/src/plan.xml`
(`pb_client_setup.Journey`). Admins see Plan, Answers, Requirements, Configure, Check examples;
contacts see My answers, Files, Review answers (+ Check examples for the main contact).
1.5 Administrator RPCs: `read_plan` (:227), `change_plan(action,key,value)` (:270-317; actions
`include_area`, `assign`, `include_question`, `mode`, `analyst`, `main`, `contact`, live:
`review_area`, `remind`), `send_invitations` (:320), `download_questions`
(`models/workbook.py:217`), `import_questions` (:386).

## 2. The Answers page

2.1 `controllers/answers.py`: `_render_answers` (:264) builds `rail` (:303-358), passed to the
template as `topics` (:369). Order = area sequence, then question sequence (:321-327); in the
approvals area one table "anchor" entry comes first, then holder/cover questions.
2.2 Entry keys: normal `id, name, state, status, example, detail` (:341-342); table entry the same
(:330-332); EXISTING "later" entry `id, name, later, status` (:335-336); retired history
`id, name, status, later, history` (:349-351).
2.3 The EXISTING "Later" = the question's pack says a prerequisite is missing
(`pack.later(company)`), no saved answer, site not live (`models/answers.py:311-335`). Such
entries are not links; `_question_scope` excludes them (:337-340); a direct URL renders
`deferred_answer` (`controllers/answers.py:284-288`). Template `later_question`:
`views/answers.xml:25-28`. Do not confuse with the new band: see the brief, "Can wait".
2.4 Per-topic `counts` (:352-356) cover non-later entries ("x of y answered" / "y questions").
`question_position` (:359-365) = "Question n of m" in the area, skipping later entries.
Previous / Next follow the flattened non-later rail ids (:415, :423, :442-443; buttons
`views/answers.xml:356-358`). With no `?question=` the first of `_question_scope` opens
(`models/answers.py:379`) or the approvals anchor (:294-296).
2.5 Left list markup: `views/answers.xml:94-109` (`<nav class="pbgs-steps" id="cs-questions">`,
one `<details>` per topic, links carry `data-question-link`). The "View all questions" dialog
repeats `topics` (`views/answers.xml:68-84`). Since `43cc63859` the page script remembers the
list's scroll position and open topics (`keepListPlace` in `static/src/answers_page.js`): it
indexes `:scope > details` of the nav, so keep the topic `<details>` as direct children and put
any new fold INSIDE a topic. Test: `test_browser_question_list_keeps_its_place`.
2.6 The page script is served as `/pb_client_setup/static/src/answers_page.js?v=<manifest
version>` (`controllers/answers.py:16-17`, `views/answers.xml:46`): bump the version whenever it
changes.

## 3. Answers, and values that came from a file

3.1 `pb.cs.answer` (`models/answers.py:14-32, 256-263`): `plan_id`, `question_id`, `state`
(open/answered/talk/passed/skipped), `value` (JSON), `revision`, `answered_by`, `delegated_to`,
`file_ids`, `active`, `prior_answer_id`, `passed_by`, `released_*`, `current_value_key` (hash of
`value`, reset by `write()` :44-47), `staff_entered`, `clarification*`, `guided_input`,
`sheet_revision`, `sheet_filename` (`models/workbook.py:23-27`). Unique (plan, question, active).
3.2 `value` shapes (`models/question_editor.py:61-139`): words `{words}`; choice
`{choice, words}`; list `{rows:[{"0":..,"1":..}]}` keyed by the lines of `answer_hint` (the shifts
editor uses `name,start,end,break`, :44-56); rules(late) rows `{from,to,outcome,who}`; path rows
`{kind,name,amount,currency}`; file `{}` with files in `file_ids`. Limits: 600 rows, 1500
characters per cell.
3.3 Pack (guided) answers: the draft lives in `value` with state `open`; confirmation cleans the
value and sets `answered` (`models/answers.py:457-481`). `guided_input` holds page state only.
`pb.cs.answer.edit` (:266-276) = one user's unconfirmed change to a confirmed pack answer.
3.4 **The workbook import is the model for pre-filling** (`models/workbook.py:278-452`):
`import_questions` → `_open_questions` → `_sheet_value(q, text)`, then a direct create (:447-450)
with `state='answered', value, revision=1, current_value_key=value_key(value), sheet_revision=1,
sheet_filename, answered_by` — only when no answer exists.
3.5 **The mark is computed, not stored** (`models/review.py:861-891`): an answer is "from a file,
unchecked" when `sheet_revision == revision` (or a reading line has `accepted_revision ==
revision`). Plain answers then get `individual_only=True` and the administrator sees "From the
client's file [name] — the client has not checked this" (:1039-1063), are left out of the bulk
update (:1313) and applied one by one (:1413; `static/src/review.js:90`). Pack answers get
`needs_confirmation=True`, which blocks apply: "Ask the client to confirm this answer first."
(:715); `_pack_confirmed` stays False while the mark is current (`models/answers.py:501-524`).
3.6 The mark clears when a client saves the plain answer (even with the same value), or on
`pack_confirm` (revision bump). A note, file or status change keeps it. A staff save with a
different value sets `staff_entered` (`models/answers.py:124-146`).
3.7 The CLIENT page shows no "from your file" label today (none found).
3.8 Entry points for a new importer: plain → `q._clean_answer(payload)` then the create of 3.4;
pack → `pack.clean` / `pack.from_answer` / `pack.from_sheet` then the same create.
3.9 Save endpoint: POST `/client-setup/answers/save` (`question, revision, action, value`),
`controllers/answers.py:518-556` → `_change_pack_answer` (`models/answers.py:719-943`); actions
`pack_submit {changes:{field:val}}`, `pack_submit_many`, `pack_confirm {}`; stale `revision`
refused (:413, :728).
3.10 Pack interface: `Pack(SettingAdapter)` `models/packs.py:90-490`, registered by
`__init_subclass__` into `_PACKS` (:98-101), `pack_for(env, q)` (:21). Methods: `choices(company)`,
`steps`/`client_steps`, `draft`, `clean`, `from_answer`, `read_answer`, `validate`, `edit`,
`prefill`, `lines`, `preview`, `current`, `compare`, `apply(payload, company, snapshot=)` →
`_save`, `confirmation`, `blocked`, `later`, undo/`restore`. `apply` is administrator-only and
refused once live (:447-456). Client view: `_pack_client_view` (`models/answers.py:535-698`).
3.11 "Usual": choices carry a `usual` key and the template can show "Usual"
(`views/answers.xml:250`), but every producer sets `False` today. (S2 work, not S1.)

## 4. Packs and plain questions the start pack touches

| Question | Pack (file:line) | Payload | Apply does |
|---|---|---|---|
| PE-03 | `JobLevels` `models/people_packs.py:154` | `rows:[{job, level}]` | jobs + levels via `_put` (:272-307) |
| PE-04 | `CostCentres` `models/people_packs.py:362` | `rows:[{code, name, team:<department id>}]` | centres, team links (needs a department first) |
| CO-01..04 | `company_details` `models/company_packs.py:196` | flat dict (`name, vat, company_registry`; `street, street2, city, zip, country_id, state_id`; `phone, email, website`; `logo_use`) | company profile |
| WF-05 | `DaysOff` `models/roster_packs.py:601` | rows `{name, date, date_to, kind: public/company/collective}` | holiday calendar leaves |
| WF-02 | `WorkWeeks` `models/roster_packs.py:346` | `{name, weeks:[[7 × shift id or falsy]]}` | `save_week` |
| WF-04 | `week_people` `models/roster_people.py:338` | `{audience: everyone/departments/names, departments:[id], people:[name], week_id, date_from, start_week, mode}` | assigns people to weeks |
| WF-08 | `late_groups` `models/roster_people.py:462` | same audience fields + `group: worker/manager` | `set_late_rule` per employee |
| LV-01 | `leave_starters` `models/leave_packs.py:1257` | `{country, keys:[..]}` | leave kinds, switched off; no undo |
| AR-03 | `approval_holders` `models/approval_people.py:161` | `{role, scope, holder, backup}` … | appointments |

4.1 WF-01 (`adapter_key="shifts"`) is GUIDED: `Shifts` (`models/packs.py:852`) is a `WorkforcePack`, which is a
`Pack`, registered under `shifts`. Its payload needs `name`, both times and `break_minutes`; saving goes through
`save_shift`. (Corrected 1 Jan 2027 after the Task 3 check: an earlier version of this file called it a plain list.)
4.2 PE-01, PE-02, PE-05, PE-06 (file shape) and PE-17 have adapter keys but NO pack and no
adapter (`models/setting_adapters.py:404-420` covers only WF and AT keys). In the administrator's
review PE-01 is `todo`, the others `manual` (`models/review.py:1091-1102`); nothing is applied.
4.3 PE-01 already has a small reader: `_departments` (`models/reading.py:215-238`) →
`workbook_text(departments=True)` (`models/reader.py:44-85`) → POST
`/client-setup/answers/departments`; shows names with "Add missing names to my answer"
(`views/answers.xml:~180-197`). Header within the first 15 rows, 600 names.

## 5. Creating master data

5.1 **People.** The Updates joiners path (`pb_updates/models/updates_joiners.py:443, 780` →
`pb.people.onboard.wizard.create_employee`, `pb_people_advanced/models/people_wizards.py:225`)
raises a hiring approval (`pb.newhire.proposal`) unless the context carries
`pb_newhire_approved_write` (:231-268), a flag reserved for the approved replay
(`pb_people_advanced/models/newhire_approval.py:52,152`). It needs a department and a contract
start, never creates departments or jobs (`updates_joiners.py:300-323`), caps a file at 200 new
people (:70) and cannot resolve a manager defined in the same file. **Do not use it for the start
pack** (SS-R4). A direct `hr.employee.create` has no approval gate among its overrides.
The legacy `employee.import.wizard` is retired and raises (`pb_updates/models/updates_retire.py:47-58`).
5.2 `hr.employee` needs `name` and `company_id`. Fields: staff number `barcode` (unique; the
standard `hr` module), also `employee_id` (`om_hr_payroll/models/hr_employee.py:13`) and
`pb_source_ref` (`pb_hr_payroll_formula/models/hr_employee.py:22`) — the records desk matches a
person by `barcode, employee_id, pb_source_ref, identification_id`, then work email, then name
(`pb_records/models/pb_records_desk.py:1219-1290`); `work_email`, `parent_id`; department, job,
work location on the version (`hr/models/hr_version.py:116,119,131`); `contract_type_id`,
`contract_date_start` (`hr_version.py:174,145`); `date_of_joining`
(`pb_hr_payroll_formula/models/hr_employee.py:31`); `payroll_country`
(`pb_hr_payroll_base/models/hr_payroll_structure_base.py:266`); `pb_clock_code`, unique per
company (`pb_clock/models/hr_employee.py:11-30`); HR contact `hrbp_user_id`
(`pb_onboarding/models/hr_employee.py:55`, a user). No cost centre on the employee: it follows
the department (`pb_org_structure/models/cost_centre.py:163-184`).
5.3 Core create also makes a work contact, subscribes channels and logs a note
(`hr/models/hr_employee.py:1341-1410`). No invitation or user creation was seen there. Mail from
other overrides or automations: UNVERIFIED — the build must prove the mail queue is unchanged.
5.4 The seat limit can refuse a create (`pb_tenancy/models/hr_employee.py:33-60`).
5.5 No contract or pay scheme is needed; People lists show a person without a contract as "not
ready" (`pb_people/models/pb_people.py:106,134,286`). Org chart behaviour: UNVERIFIED.
5.6 Structure. `hr.department`: `name`, company defaults to the current one, `parent_id`
company-checked (`hr/models/hr_department.py:19-23`); no facade. `hr.job`: name unique per
company, `no_of_recruitment` defaults to 1 (`hr/models/hr_job.py:21,42`); client set-up's recipe
for a job that arrives closed is `JobLevels._put` (`models/people_packs.py:272-307`):
`pb.org.structure.add_job` (`pb_org_structure/models/org_board.py:298`),
`pb.orgchart.close_role` (`pb_orgchart/models/pb_orgchart_write.py:500`), `set_pause('role', …)`
(`org_board.py:735`). `pb.job.level`: `save_level` (`org_board.py:387`). `pb.cost.centre`
(`code, name, company_id, note, active`, `cost_centre.py:51-75`): `save_cost_centre`,
`set_team_cost_centre` (`org_board.py:521,571`). These facades require HR manager or system
(`pb_org_structure/models/org_common.py:54,70`). `hr.work.location` requires name, company, type
and `address_id` (`hr/models/hr_work_location.py:13-19`); no facade.
5.7 A new site starts with an "Administration" department holding the administrator's employee
(`hr/data/hr_data.xml:5,193-196`) and work locations Home, Office, Other (:135-151). No custom
code hides them. Tenant provisioning clean-up: UNVERIFIED.

## 6. Holidays, shifts

6.1 Holidays are `resource.calendar.leaves` with `pb_holiday_kind`. Client set-up saves through
`pb.workforce.setup._guided_holidays().add_day_off(date, name, kind, date_to)`
(`pb_workforce_setup/models/holidays.py:344`); needs a company working calendar.
6.2 Country lists: `pb_timeoff/data/standard_days.json` (IN, ID, VN, SG, AU, MY, PH, NZ for
2025-2029, plus TH, US, GB; VN 2027 = 15 rows) and `pb_workforce_setup/data/holiday_suggestions.json`
(VN 2026-2027, 10 rows for 2027). The two differ: use `standard_days.json` and say so in the
report if that is wrong.
6.3 Shifts: `save_shift(vals, shift_id)` with `name, start, end, break_minutes, color`
(`pb_workforce_setup/models/setup.py:300-349`; time format UNVERIFIED); weeks
`save_week(vals, week_id)` with `name, weeks` (:479). Edits need attendance manager or system (:61).

## 7. Files, Excel, security

7.1 Answer attachments: `_attach_answer_file` (`models/answers.py:992-1022`), 10 MB, credential
check on the file name, private `ir.attachment`, route `/client-setup/answers/file`. Shared
library `pb.cs.source` (`models/collection.py:72-100` type and size, :186-217 access).
`credentials.py` scans text and file names; the workbook import scans cells.
7.2 Reading limits today: `models/reader.py` 10 MB, 2000 zip entries, 40 MB unzipped, 8 sheets,
1000 rows, 128 columns; workbook import 200 entries, 16 MB, 25 sheets, 850 rows, 6 columns.
7.3 Libraries in use: `openpyxl` (read and write, with `DataValidation`:
`models/workbook.py:216-276`, a signed `properties.identifier`, `_cell`) and `xlsxwriter`
(`controllers/review.py:3`). Downloads are RPC methods that return base64, or the controller
`/client-setup/to-do.xlsx` (`controllers/review.py:12`).
7.4 Groups: Viewer, Manager, client contact (`security/access.xml`). A client contact is a share
user in `group_cs_client` with a `pb.cs.contact` (`models/answers.py:295-309`) and can never also
be staff (`models/access.py:14-18`). The analyst is `plan.analyst_id` in analyst mode
(`models/review.py:124-138`). Model ACLs are for `base.group_system` only
(`security/ir.model.access.csv`): everyone else goes through `sudo` service methods that check
scope themselves. Non-sudo writes by clients are blocked (`models/access.py:25-33`).
7.5 **Route fence**: an allowlist at `models/access.py:40-59`. A new client route must be listed
there or contacts are redirected (GET) or get 403 (POST).
7.6 Translations: `i18n/vi_VN.po`, `i18n/id_ID.po`; English is the source. Question text:
`model:pb.cs.question,…`; page text: `model_terms:ir.ui.view,arch_db:…`; Python and JS: `code:`
with `#. odoo-python` / `#. odoo-javascript` reference comments. Standing rule (memory "PO
translation loading rules"): an entry needs the right reference comment, the exact source string
and a module match, or it silently does not load.

## 8. Tests and checks

8.1 `tests/common.py` (`start_pay_scheme`, `plain_section`); `tests/test_guided_client.py:20-46`
`setUpClass`: not live, a new company, a plan via `_admin_plan` with all areas on, a portal client
with a contact set as main; helpers `_sign_in_reader` (:48), `open_question` (:57), `reopen` (:64).
Tags `('post_install', '-at_install')`.
8.2 `docs/handovers/clientsetup/check_question_bank.py` and `check_setup_packs.py` enforce wording
and pack registration invariants; neither checks list order. Not run in the study.
8.3 Local test facts (1 Jan 2027): use the local test venv's python (`~/odoo19/venv/bin/python`) (it now has
`websocket-client`, so `browser_js` tests really run); the HTTP tests time out at 12 s when
several runs share the machine — re-run alone before calling a failure real;
`test_browser_sixty_requests_filter_copy_money_and_durable_preview_at_386` and
`test_pay_client_browser_table_layout` fail on unchanged main on the local copy (not ours).
In a `browser_js` test, links inside a folded `<details>` still match selectors: pick links under
`details[open]`.
