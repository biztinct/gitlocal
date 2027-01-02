# OPENROLE P1 — the studio, the three required steps, Check and open

Read first, fully: `OPENROLE_PROGRAM.md` (OD1–OD4, DR1–DR8), `OPENROLE_LEDGER.md`
(R1–R16 are binding), then `OPENROLE_FACTS.md` §1, §2, §9, §10, §11, §12, §14, §15,
§16. Line numbers there were read on `a52631b55`: treat them as verified, do not
re-derive, but open the code before changing it.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`). Look-and-feel reference (read-only, do NOT copy into the repo — it
quotes client figures): `/Users/adity/Documents/GitHub/gitlocal/docs/design/open-role-studio-poc.html`
(mock-up view, steps 1, 2, 3, 10 and the right column).

Module: `pb_hiring` 19.0.2.31.11 → **19.0.2.32.0**. No other module changes except
additive shell props if truly needed (R14).

## 1. Scope

1. A new client action **"Open a role"** on the shared guided shell, four steps in
   P1: `role` The role · `signoff` Budget and sign-off · `team` Hiring team
   (group `required`) · `check` Check and open (group `finish`).
2. A server facade `pb.hiring.role.studio` that creates the role as a draft
   (`state='setup'`), saves each step, runs a budget check that saves nothing,
   and opens the role.
3. Sign-off as four plain choices (§4), acted on when the role is opened.
4. Doors: the board's "Open a role" / "Open the first role" buttons open the
   studio; a role still being set up gets a "Continue set-up" door.
5. The quick "Open a role" dialog is retired from the screen.
6. en + vi_VN + id_ID, tests, browser walk, release to the five databases.

## 2. Binding non-goals

- No stages, interviews, advert, form, publishing steps (P2–P5). Do not draw
  placeholder steps for them.
- Do not touch the Details tab, the native record form, the "Raise a hiring
  request" wizard, the "Ask a manager" sheet, or their verbs (`new_role`,
  `create`, `ask_manager` stay and keep passing their tests — the Ask sheet and
  `tools/rfit_f4_walk.py` call them).
- No change to the approval engine modules, record rules, groups, or who may see
  a confidential role.
- No change to pb_learn, the helper's prompt text, or sentences that name the
  Details tab (DR8).
- The studio edits only roles in `state='setup'`. Any other state → go to the
  role page (edit mode is P6).
- No real email leaves during tests; nothing is created on rize or sudima.

## 3. Architecture (exact seams)

**Precedent to clone:** Leave policies — `pb_leave_setup/static/src/js/policy_studio.js`,
`…/xml/policy_studio.xml`, `pb_leave_setup/models/policy_studio.py`,
`tests/test_policy_studio.py`, `tests/test_policy_static.py` (FACTS §12.B.1, §12.D).
Borrow from Add employee only the one-component-per-step pattern with one `api`
object. Heed the "Do NOT copy" list in FACTS §12.D.

### 3.1 Files (new unless marked)

| File | What |
|---|---|
| `models/role_studio.py` | `pb.hiring.role.studio` (AbstractModel) + the three new fields on `pb.hiring.requisition` (`_inherit`) |
| `models/__init__.py` (edit) | import after `countries_f2` (needs every earlier override) |
| `views/role_studio_action.xml` | `ir.actions.client` `action_pb_hiring_role_studio`, name "Open a role", tag `pb_hiring_role_studio`, path `open-a-role` |
| `static/src/js/role_studio.js` | client-action root (calls `useGuidedStudio` — G-1), shared `api`, save loop |
| `static/src/js/role_studio_steps.js` | `StepRole`, `StepSignoff`, `StepTeam`, `StepCheck`, `RoleSoFar` (side card 1), `RoleExample` (side card 2) |
| `static/src/js/role_studio_words.js` | step list + every label as `_t` getters |
| `static/src/xml/role_studio.xml`, `static/src/scss/role_studio.scss` | prefix `pbor-` (grep it free; LP18) |
| `static/src/js/hiring_requests_p3.js`, `static/src/xml/hiring_requests_p3.xml`, `static/src/xml/hiring_board.xml`, `static/src/js/hiring_board.js` (edits) | doors (§3.5) |
| `tests/test_role_studio.py`, `tests/test_role_studio_static.py`, `tests/__init__.py` (edit) | tag `openrole_p1` |
| `__manifest__.py` (edit) | data file, assets (after the board files, before nothing order-sensitive), version |
| `i18n/vi_VN.po`, `i18n/id_ID.po` (append) | R5 |

### 3.2 New stored fields on `pb.hiring.requisition` (all `copy=False`, nullable — no migration needed)

| Field | Type | Meaning |
|---|---|---|
| `pb_signoff_path` | Selection `ask` "Ask the manager" / `figures` "I have the figures" / `agreed` "Already agreed" / `none` "No sign-off needed" | the choice made on step 2; empty on roles made any other way |
| `pb_outside_agreed_by_id` | Many2one `hr.employee` "Agreed by" | path `agreed` only |
| `pb_outside_agreed_on` | Date "Agreed on" | path `agreed` only |

Everything else uses existing fields (FACTS §1.1): `title`, `department_id`,
`company_id` (= the department's), `country_id`, `location`, `headcount`,
`role_type`, `scorecard_family`, `is_confidential`, `pb_role_level`,
`pb_staff_posting` (ONLY if `'pb_staff_posting' in Model._fields`), `budget_cost`,
`currency_id`, `pb_target_close_date`, `requirements`, `requested_by_id` (hiring
manager, DR3), `recruiter_id`, `reporting_manager_id`, `ask_message`,
`remind_every_days`.

### 3.3 Facade `pb.hiring.role.studio`

Gate `_gate()`: `self.env['pb.hiring']._can_recruit()` else `AccessError` "Opening
a role is for the hiring team. Ask your talent lead." Every public method starts
with it; methods that take a role also `check_access('read'|'write')` on it as
the user and require the role's company ∈ `env.companies`.

| Method | Returns / does |
|---|---|
| `blank()` | `{role: defaults, options, me, can_template: _can_write(), signoff_facts, checks: [], status}` — nothing saved. Defaults: headcount 1, `role_type` `new_role`, currency = company's, recruiter = me if I am in `journey_options()['recruiters']`. |
| `load(role_id)` | same shape with the saved values, `stamp` (`write_date`), `state`, `request_state`, `checks`. A role not in `setup` → `{ok: False, moved: True, id}` (client goes to the role page). |
| `options` (inside both) | `departments` (as `get_board`), `countries` = countries of the company's `pb.hiring.country.rule` rows first (flag `usual: True`), then the rest (FACTS §16.2-20), `role_types` (`ROLE_TYPES` labels), `kinds` (`ROLE_FAMILIES` labels), `recruiters`, `currencies` (active), `staff_posting` options or `False` when the field is absent |
| `team_defaults(department_id, country_id)` | saves nothing: `{manager: {id,name} (department manager's employee), recruiter: {id,name} from `rule_for(company, country)`, lead_name (rule `ta_lead_id` else `recruiter_manager_id`), kind (from `stage.preset._match`), paused: sentence or ''}` |
| `find_people(query, limit=8)` | active employees of my companies by name: `[{id, name, job, department}]` — used by the hiring-manager, reports-to and agreed-by pickers (the "Ask a manager" sheet lists ALL staff in a select: do not copy that) |
| `budget_check(vals)` | saves nothing. Same sums as the product (GS-15): build the answer from `_read_budget()` on `Model.new({...})` (or factor the body into a helper both call — no duplicate maths). `{status: unknown/within/over, remaining, currency: {symbol, position, digits}, over_by, note, told: [names from `_budget_people()`]}`. Money masking rule of RC54–RC56 applies: this facade is recruiters-only, so figures are shown. |
| `save(role_id, vals)` | whitelist = §3.2 list. `role_id` False → **create** (requires title + department; pass `recruiter_id` = chosen, else country-rule recruiter, else me — DR2; pass `scorecard_family` when chosen; `requested_by_id` = chosen hiring manager, else department manager's employee, else my employee). Else write, only while `state == 'setup'`. Runs `with_context(lang='en_US')` in a savepoint; model errors re-worded per step. Returns `load(id)` or `{ok: False, step: '<key>', field, message}` (G-5: step KEY). Hiring-paused refusal from `pb_org_structure` → step `role`, its own sentence. `none` path with a non-replacement `role_type` → refusal on `signoff` (OD1) — enforced here AND in `open`. |
| `checks(role_id)` | `{rows: [{kind: ok/warn/bad, title, line, step}], next: [sentences], can_open}` (§5) |
| `open(role_id)` | re-runs `checks`; any `bad` row → `{ok: False, checks}`. Else acts on the sign-off path (§4), then `_open_for_candidates()`. Returns `{ok, id, name, title, next: [sentences], request_label}`. Runs once: a role already `open` returns ok without repeating anything. |
| `confirm_agreed(role_id)` | gate `_can_write()` (talent lead / head of hiring). For a role with path `agreed` whose request is not yet agreed: marks it agreed (§4). |
| `discard(role_id)` | only `setup`, no candidates, request never asked/sent: `action_close(note='Set-up was cancelled.')` (never unlink). |

### 3.4 Client

- Root `PbRoleStudio`, registry `actions` tag `pb_hiring_role_studio`. Start keys:
  role id from `props.action.context.pb_role_id` / `props.state.role` /
  `router.current.role`; step from URL (shell does this for its own action).
- `useGuidedStudio({steps, status, backXmlid: 'pb_hiring.action_pb_hiring_hub',
  locked: key => !this.id && key !== 'role', onLeaveStep: () => this.save(),
  primary, beforeLeave, dirty, inactive})`. Steps carry `heading` (a question),
  `lead` (one line), `group`, `lockHint` "Name the role first".
- Save model = Leave policies' (FACTS §12.B.1 "Save/autosave"): one in-flight
  save, revision counter, `studio.state.saved` shown, refusal keeps the person on
  the step, amber band at the top of the stage, field error under the input, rail
  step `warn`. New role: `saved = "unsaved"` (G-3); unsaved step-1 answers mirrored
  to `sessionStorage` `pb_or_new:<company>:<user>`.
- Status lines are the person's own data (GS-7): `role` → "Agro Operator ·
  Agronomy · 2 seats"; `signoff` → "Ask Linh Tran" / "No sign-off needed —
  replacement"; `team` → "Minh Pham recruits"; `check` → "3 things to finish" /
  "Ready to open".
- Step bodies (one decision per card; use `GsChoiceTiles`, `GsField`,
  `GsBigNumber`, `GsSwitchRow`, `GsChecklist`, `GsExample`, `GsDone`, `gsIcon`):

**Step `role` — "What role are you opening?"**
Title* · Department* · Country (usual ones first) · Where they would work ·
How many people (stepper 1–500) · Why it is needed (`role_type`, 4 tiles) ·
Kind of role (`scorecard_family` tiles, "Usual choice" = `team_defaults().kind`) ·
Confidential (switch; one line: "Kept off the careers page and referrals") ·
folded "More": Level, Who can apply (only when the field exists).
On department/country change call `team_defaults` and pre-fill ONLY fields the
person has not touched.

**Step `signoff` — "Who agrees the cost of this role?"** see §4.

**Step `team` — "Who is hiring for this role?"**
Hiring manager (`requested_by_id`, people picker, default department manager) ·
Recruiter (`recruiter_id`, from `recruiters`, default per §3.3) · Reports to
(`reporting_manager_id`, default = hiring manager) · a quiet read-only line
"Talent lead told: <lead_name>" (or "No talent lead set for <country>" with a
link to Hiring set-up for `can_template` users). Do NOT show The job, The advert
in use, Advertised, The one we want, Recruiter's manager.

**Step `check` — "Ready to open this role?"** §5.

- Side card 1 "THE ROLE SO FAR": ring (`studio.count`/3 required), title, facts
  (Department · country, Seats, Why, Sign-off, Hiring manager, Recruiter — "Not
  set" grey), readiness `GsChecklist` from `checks`.
- Side card 2 (`GsExample`, dark): on `signoff` = "BUDGET CHECK" from
  `budget_check` (debounce 250 ms via `studio.later`, latest-wins via
  `studio.ask` wrapped in try/catch — G-2): one big result ("Within budget" /
  "Over by 12,000,000 ₫" / "No budget to compare with"), a `GsSplitBar`, rows:
  left in the department's budget, this role, who is told if over. On the other
  steps = "WHEN YOU OPEN IT": the numbered `next` sentences from `checks`.
  One currency symbol, once (the old screen prints "0 ₫ ₫").

### 3.5 Doors

- `hiring_board.xml:85-87` and `:245-247` ("Open a role", "Open the first role",
  shown when `canRecruit`): keep `data-coach="hi-raise"`, change the handler to
  `doAction('pb_hiring.action_pb_hiring_role_studio')`.
- Remove the quick dialog block `hiring_requests_p3.xml:179-205` and
  `startOpenRole`/its submit in `hiring_requests_p3.js:25-54`. Keep `_act_new_role`.
  Leave the `.po` entries.
- A role in `state == 'setup'` and `canRecruit`: the role page shows ONE primary
  "Continue set-up" (→ studio with `additionalContext: {pb_role_id}`); the board's
  "Next:" box for such a role says the same. Existing Publish / Add a candidate /
  Ask a manager buttons stay where they are (P6 tidies them).
- Done card → "Go to the role" = the board action with context `pb_role_id`
  (FACTS §14 row 17), "Back to Hiring" = `studio.exit()`.
- Command palette: add "Open a role" (keywords: new role, vacancy, hire) for
  hiring groups, in the RECRUIT block 4000–4099 (free row, e.g. 4030).

## 4. Sign-off (step `signoff`) — DR4, OD1, OD2

Four `GsChoiceTiles` (title + one line). The choice is stored in
`pb_signoff_path`; **nothing is sent or changed in the request until Open.**

| Tile | Asks for | At `open()` |
|---|---|---|
| **Ask the manager** — "They get a short page to fill in" (usual choice) | Hiring manager (same field as step 3), optional note (`ask_message`), remind every N days (`remind_every_days`, default 2). Cost may stay empty ("The manager fills it in"). | `_ask(employee, message, every)` → request `asked` |
| **I have the figures** — "You send the request in yourself" | Expected yearly cost (`GsBigNumber`, `budget_cost` + `currency_id`), Needed by (`pb_target_close_date`), What the person needs to be able to do (`requirements`, short text) | make sure ≥1 interview step exists (if `step_ids` is empty, create one `pb.hiring.step` per visible round stage the usual way — read `_save_focus`, `requests_p3.py:821-838`, and FACTS §3.8; this is the stop-gap until P3), then `_request_send_in()`. Its own checklist decides (FACTS §9.6): anything missing is a `bad` row on Check with a jump to the step that holds the field. |
| **Already agreed** — "Agreed outside the system" | Agreed by (people picker) and Agreed on (date, not in the future); cost optional | If the opener `_can_write()`: mark the request agreed at once. Otherwise: leave the request as it is, and give each talent lead of the role's company (`_talent_leads()`) ONE to-do "Confirm the sign-off recorded for <title>" (no mail when the company's notify switch is off); the talent lead confirms with `confirm_agreed`, offered as a button on this step. |
| **No sign-off needed** — "A replacement for someone who left" | nothing | Only when `role_type` ∈ replacement, sensitive_replacement (OD1); otherwise the tile is disabled with the line "Only for replacements — a new seat needs sign-off". Marks the request agreed at once. |

"Mark the request agreed" = the smallest existing seam that leaves
`request_is_agreed` True, `agreed_on` stamped, `_offer_block_reason() == ''`, and
the `request_agreed` event fired once (read `_request_write`, `_on_request_agreed`,
`hooks_p8.py:248`; R7). Add ONE timeline note in plain words naming who chose
what: "No sign-off needed: a replacement. Recorded by <recruiter>." / "Already
agreed by <name> on <date>. Recorded by <recruiter>." Report which seam you used.

Under the tiles, ONE quiet line built from `signoff_facts` (server):
- route names: "Agreed by: <`_agree_holders_names()`>" (+ the company's named
  approver when set) — never "Finance";
- when the company's route is "No approval needed": "In this company a request is
  agreed as soon as it is sent in";
- when `advisory(env)` is on: "Offers do not wait for sign-off in this company";
  otherwise: "An offer cannot be sent until this is agreed" (OD2 — no other gate).

## 5. Check and open (step `check`)

`checks()` rows (server decides; the client only draws):
- `bad`: no title/department; hiring paused; path missing; path `figures` with
  anything `_missing_for_send_in()` lists (each row jumps to the step holding the
  field: role → country/location/why; signoff → budget/close_by/needs; team →
  reports_to); path `agreed` without who/when; path `none` on a non-replacement;
  path `ask` with no hiring manager or a hiring manager with no work email.
- `warn` (never block): no country; no recruiter could be resolved; over budget
  ("Over by X — <names> will be told"); no talent lead for the country.
- `ok`: one row per finished step in the person's own data.

`next` = what will happen, numbered, real names: who is emailed/asked, where the
role appears, "You can add candidates and publish it from the role", and the
offer line from §4. Same list on side card 2 and on the done card.

Body: `GsChecklist` with "Go to step" jumps, then the `next` list, then ONE
primary **Open the role** (disabled while any `bad`; G-4) and a ghost "Cancel
this set-up" (`studio.confirm`, then `discard`). After Open: `GsDone` — title
"<title> is open", the `next` list, "Go to the role" / "Back to Hiring".

## 6. Numbered tests (`tests/test_role_studio.py`, base `P3Case` — FACTS §15.2)

1. `blank()` as recruiter returns options, defaults, usual countries first; as a
   plain employee raises AccessError with the plain sentence.
2. `save(False, …)` without title or department → refusal step `role`, nothing created.
3. `save(False, …)` creates ONE role: `state=='setup'`, `request_state=='none'`,
   stages + form pre-filled, company = the department's.
4. Create sends no mail and makes no to-do for the recruiter or lead (count
   `mail.mail`/`mail.activity` before/after) even when another recruiter is chosen.
5. Default hiring manager = department manager; chosen one wins; `requested_by_id` set.
6. Whitelist: `state`, `request_state`, `budget_confirmed`, `request_token` in vals are ignored.
7. `save` on a role that is `open` is refused; `load` of it returns `moved`.
8. Hiring paused (only if `pb_org_structure` is installed — else skip) → refusal on `role`.
9. `team_defaults` returns the country rule's recruiter and lead, saves nothing.
10. `budget_check` within / over / unknown (other currency) match `_read_budget`
    for the same figures, and write nothing (compare `write_date`).
11. Path `ask`: `open()` → `request_state=='asked'`, role `open`, ONE ask mail to
    the hiring manager, `asked_employee_id` set.
12. Path `figures` complete: `open()` → request `sent_in` (or `agreed` where the
    route is "No approval needed"), ≥1 interview step exists, role `open`.
13. Path `figures` incomplete: `checks` lists each missing thing with the right
    step; `open()` returns `ok False` and changes nothing.
14. Path `none` + replacement: agreed, `_offer_block_reason()==''`, one timeline note.
15. Path `none` + new role: `save` refuses on `signoff`; a direct `open()` refuses too.
16. Path `agreed` as talent lead: agreed at once. As recruiter: not agreed, one
    to-do per talent lead; `confirm_agreed` as recruiter raises, as talent lead agrees.
17. `open()` twice: second call ok, no second mail/to-do/note.
18. After `open()`: `job_id` set, `opened_on` set, notices told once (`pb_told`).
19. `discard` closes a clean draft; refuses one whose request was asked.
20. A stranger (not hiring, not department head — RF13) cannot `load` another's draft.
21. Old doors still work: `_act_new_role` and `TestOpenARole` pass unchanged.

Static (`tests/test_role_studio_static.py`, clone `pb_leave_setup/tests/test_policy_static.py`):
S1 no vendor word, no emoji in the new xml/js; S2 every icon name exists; S3 exact
`_t` import and literal first argument; S4 every new string has vi_VN and id_ID
entries with the three comment lines and no "odoo" in a msgstr; S5 the action tag
is registered in JS and XML; S6 no `pbgs-` selector in `role_studio.scss`, no bare
`min(`/`max(`; S7 `hi-raise`, `hi-wizard`, `hi-askform` anchors still present;
S8 the new files are in the manifest and in the named source gates (R16).

Also run: the whole `recruit_p3`, `recruit_p1`, `rfit_f1`…`rfit_f4` tags and the
full `/pb_hiring` suite old-vs-new on the same DB copy (R12 baseline).

## 7. Verify, release, report

1. Local tests (R12) → browser walk (R13) on a local copy as `demo.recruiter` and
   `demo.talentlead` (payobook demo logins, RECRUIT_LEDGER:108-114): open a role
   by each of the four paths; leave mid-way and "Continue set-up"; refusal on each
   step; widths, dark, vi, id, keyboard; console clean.
2. Self-review against this file, the ledger, and the GS section-10 checklist.
3. Commits (R10): (a) server + tests, (b) screen + doors + languages, (c) docs.
4. Server clone check (stored fields): own clone of last night's rize backup,
   `-u pb_hiring --test-tags openrole_p1`, then drop the clone and its addons copy.
5. Rebase on `origin/19.1`, re-run tag `openrole_p1`, push to `19.1`, add the
   PENDING row, then `WHO=ClaudeOPENROLE tools/release.sh risky pb_hiring pb_hiring`
   (+ any other ready rows, R11). Read the RESULT line. **If anything in 1–4
   failed and you could not fix it, do NOT release — report.**
6. After release: on payobook as `qa.test@payobook.com` or the demo recruiter open
   the studio, save step 1 of a role named "DEMO Studio check", cancel the set-up;
   confirm the version on all five databases; mark the PENDING row Released; push.
7. Write `OPENROLE_P1_REPORT.md`: what was built (files), deviations from this
   handover and why, the seam used for "mark agreed", test table (number →
   pass/fail, counts "N of M"), baseline comparison, browser-walk matrix, GS
   checklist, release RESULT + timings + versions ×5, new gotchas (also added to
   the ledger as `OR1…`), and open questions for the designer. Add the phase-log
   row in the ledger.

Your final message: the report path, pass/fail counts, whether it is released,
every deviation, and anything the owner must decide — in that order.
