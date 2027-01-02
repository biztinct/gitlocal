# GROUPINGS P3 — a route step picks its grouping (engine + step picker)

Read `GROUPINGS_LEDGER.md` (decisions, architecture §3, rules §5, facts §6, all GQ entries),
then `GROUPINGS_P1_REPORT.md` and `GROUPINGS_P2_REPORT.md` (where a report differs from this
handover about what exists, the report wins). Visual + wording reference:
`docs/design/groupings-poc.html`, tab 4 ("Use it in a route").

## 1. Scope

Behind the flag `pb_group.groupings` (still OFF in production):

1. A `role` step can say which grouping it looks at: "The **HR lead** for the person's
   **country of work**". Stored as `who.scope = 'grouping'`, `who.grouping = <pb.grouping id>`.
2. The engine resolves such a step through a registry hook (it must not import `pb_group`),
   using the request's employee — for every kind of request, including batches.
3. The step picker, the route sentence, the "This step would go to" preview, the coverage
   scan and the People & backups gap check all understand grouping-scoped steps.
4. "Choose by country of work" is no longer offered for NEW steps when the flag is on.

### Binding non-goals

- Existing steps are not converted. `who.mode == 'country'` and `who.scope in
  ('area','company')` keep their exact behaviour, validation, wording and UI (an existing
  country step stays viewable and editable; only the tile for choosing it afresh is hidden
  when the flag is on).
- No change to `responsibility.resolve`, to any role's `fallback_to_company`, to bindings,
  to the ~24 models' own `_approval_context`, to the Inbox, or to the spreadsheet import.
- Flag off ⇒ the picker, sentences, validation of existing routes, and runtime are
  byte-identical to today. A definition containing `scope: 'grouping'` cannot be saved while
  the flag is off.
- No Workflow Studio work (P4). No Learn/lesson changes (P4).

## 2. Verified plumbing (do not re-derive)

Engine module `biz_approval_workflow`:
- `models/definition.py`: `WHO_MODES` (:31); `normalise` fills step keys (:86-96); `validate`
  (:231); for `role` mode the value of `who.scope` is NOT validated today (:305-311) — the
  UI writes `'area'` or `'company'`. Country mode validation :318-327 (decider
  `'manager:country'`), label "Approver by country of work" (:121-122). Error-code style:
  `unknown_role`, `no_countries`, `bad_country_rule`… `D.sentence` / `who_label` produce the
  server-side route sentence (used via `version.summary`, `models/workflow.py:135`).
- `models/engine.py`:
  - `_resolve_step_people` (:409-509). Role branch (:433-462): keys = `['']` if
    `scope == 'company'` else `ctx['scope_keys']`; failure blocks with `person_missing` and a
    fix `assign` whose arg is `role|firstkey`; pools return members with `pool=True`,
    otherwise holder + backup.
  - Country precedent to CLONE for the employee and the frozen fact: `submit` sets
    `facts['approval_work_country']` only when a step uses country mode (:995-999);
    `_country_route_employee` (:387-407) finds the employee (the record itself, its
    `employee_id`, the chain employee, else a user lookup; for `hr.payslip.run`
    `pb_prepared_uid`/`create_uid`; one subject → that subject; otherwise the submitter).
  - `coverage_scan` country handling (:885-893); `preview` (:213).
  - Retries rebuild context from the frozen request via `_ctx_from_request` (:1892-1907) —
    anything you need at retry time must live in the request's frozen facts.
- `models/chain_shim.py`: registry precedent `SCOPE_RESOLVERS` (:56), `SCOPE_CATALOGUES`
  (:60), `register_scope_resolver` / `register_scope_catalogue` (:160-169).
- `models/responsibility.py` `resolve(company, role, scope_keys, on_date)` (:165-199):
  appends `''` when `role.fallback_to_company`; otherwise strips `''` unless it is the only
  key (ledger AM7).

Screens module `pb_approval_config`:
- Division registration precedent: `models/seed.py:50-81`.
- Facade: `get_workflow` returns `country_options` / `country_people`
  (`models/matrix_facade.py:427-428`); `preview` (:678, sample employee for `work_country`
  :696-704); `_roles_in_use` (:929-947); P2 added `_role_groupings_in_use` reading
  `who.scope == 'grouping'` / `who.grouping`.
- Picker: template `pb_approval_config.PickerDrawer` (`static/src/xml/builder.xml:913`);
  options list `static/src/js/picker_drawer.js:72-86` (country option :75-76; country editing
  :110-113,159-162,179-220,263-264; editor template `builder.xml:999-1027`); role editing =
  two selects "Responsibility" (`setRole`) and "Taken from" (`setScope`, options `area` /
  `company`) at `builder.xml:949-965`; choosing role mode defaults `scope='area'`
  (`picker_drawer.js:164-167`); "Who holds it today" reads `get_people` cells
  (`picker_drawer.js:142-149`).
- "This step would go to": `builder.xml:1077-1096`; `resolveFor` → `previewOf`
  (`builder.js:439-442,830-836`) → `pb.approval.matrix.preview` → `engine.preview`.
- Sentence: server `D.sentence`; JS mirror `static/src/js/sentence.js:169-212` (`whoPhrase`
  :101-124) used while editing (`builder.js:278`). Step card lines `builder.xml:226-228`,
  `builder.js:598-611`.
- Tests: `tests/common.py` `MatrixCase`; `tests/test_country_approver.py` is the closest
  precedent for an end-to-end step test (save, publish, `ask()`, seat check).
- GQ2: the `.pot` is stale — add msgids by hand to `.pot`, `vi_VN.po`, `id_ID.po`.
  `biz_approval_workflow/i18n` has `vi_VN.po` and `id_ID.po` and NO `.pot`.

## 3. Design

### 3.1 Engine hook (in `biz_approval_workflow`, generic — no `pb_group` import)

In `chain_shim.py`, next to the scope registries:

```python
GROUPING_PROVIDERS = []   # fn(env) -> provider object/dict with the callables below
register_grouping_provider(provider)
```

A provider exposes three callables (plain functions taking `env` first):
`exists(env, ref) -> bool`, `label(env, ref) -> str` (lower-case phrase for sentences,
e.g. "country of work"), `key_for(env, ref, employee, on_date) -> {'key','label'} | None`,
`catalogue(env, ref, company) -> [{'key','label'}]`. `ref` is the int stored in
`who.grouping`. With no provider registered, `scope: 'grouping'` is invalid.

`pb_approval_config/models/seed.py` registers the provider next to `_division_scope`,
delegating to `pb.grouping`: `exists` = live + flag on; `key_for` =
`scope_key_for(employee, on_date)`; `catalogue` = `scope_options()`; `label` = grouping name
lower-cased (keep the name as typed if it is not plain lower-casable).

### 3.2 Definition

- `who.scope == 'grouping'` requires `who.grouping` = int > 0 that `exists`; new error codes
  `no_grouping`, `unknown_grouping`, each with a plain-words message
  ("Choose which grouping this step looks at." / "That grouping was put away. Choose
  another.").
- `who_label` / `D.sentence` for such a step: "the <role> for the person's <label>".
  Company scope: "the <role> for the whole company" stays as today's wording — do not change
  existing phrases.
- A decider token for independence checks consistent with how role steps are tokenised
  today (role + scope) — include the grouping ref so two steps on different groupings are
  distinct.

### 3.3 Runtime

- `submit`: when any step has `scope == 'grouping'`, find the employee with
  `_country_route_employee` and freeze, for each distinct grouping ref used,
  `facts['approval_unit_keys'] = {str(ref): {'key': 'unit:12', 'label': 'Vietnam'}}`
  (`key` `''` when the person has no unit). Freezing makes retries and audits stable even if
  units are merged later.
- `_resolve_step_people`, role branch, `scope == 'grouping'`: keys = `[frozen key]` if any,
  then ALWAYS `''` as the last key — whatever the role's `fallback_to_company` says (owner
  decision D4: a unit with nobody named is covered by the whole-company person). Implement
  by resolving in two tries (unit key alone; then `['']` alone) rather than by changing
  `resolve`. If the frozen key points at an archived unit (merged since), re-ask the
  provider for the current key once, then fall back. Nobody found → blocked with
  `person_missing`, fix `assign` arg `role|<unit key or ''>`, message naming the unit
  ("Nobody is the HR lead for Vietnam, and nobody is named for the whole company.").
- `preview` and `coverage_scan`: for a grouping step iterate the provider's `catalogue`
  (plus the "no value" case → company holder) and report, per unit, the person, "whole-
  company cover", or the gap. Reuse the country branch's structure.

### 3.4 Facade

- `get_workflow` gains (flag on) `groupings: [{id, name, phrase, icon, main}]`.
- `preview` accepts the sample employee already used for country; return for a grouping
  step `rows: [{unit, people, who, via: 'unit'|'company'|'gap'}]` + the single-person
  answer for "Try a person".
- People & backups (P2 code): confirm `_role_groupings_in_use` now lights real gaps; the
  `used_by` chips show "Time off · by country of work".

### 3.5 Picker and sentence (UI)

Per the mock-up: when "Somebody's responsibility" is chosen, ONE sentence line replaces the
two selects when the flag is on:

> The [HR lead ▾] for [the person's country of work ▾]

Second select options: "the whole company" (`scope:'company'`), then one per live grouping
"the person's <phrase>" (`scope:'grouping'`), and — only if the step already has it —
"its part of the business (as set up before)" (`scope:'area'`, legacy; never offered
afresh when the flag is on). New role steps default to "the whole company" when the flag is
on. Below it: "THIS STEP WOULD GO TO" table (unit · headcount → person / "<name> —
whole-company cover" / rose "Nobody — requests would stop"), a "Name the people" button
that opens People & backups on that grouping, and "Try a person".
The "Choose by country of work" tile is hidden for new steps when the flag is on; a step
that already uses it shows it selected and fully editable. Update BOTH sentence builders
(Python and `sentence.js`) and keep them word-identical for the new phrase; the step card
sub-line reads "By <phrase>".

## 4. Safety rails

- Flag off: definitions with `scope:'grouping'` refuse to save/publish; picker unchanged.
  A PUBLISHED route already using a grouping must keep resolving even if the flag is later
  switched off (runtime never checks the flag; only authoring does).
- A grouping referenced by a draft or published step cannot be put away: extend
  `_grouping_in_use` (pb_group cannot read workflow JSON from `pb_approval_config`… it CAN
  read `biz.approval.workflow.version` since `pb_group` depends on
  `biz_approval_workflow`) to list the routes using it.
- Engine code paths for all other modes/scopes untouched — prove with the existing suites.

## 5. Numbered test cases

1. Validation: `scope:'grouping'` without / with unknown / with archived grouping → the new
   codes; with a live one → valid. Flag off → refused.
2. Sentence (Python) for a grouping step; JS mirror produces the same words (static test
   comparing the phrase template is enough).
3. End-to-end (clone `test_country_approver`): Time-off-like request, step "HR lead for the
   person's <grouping>": employee in unit A with a unit holder → that holder seated;
   employee in unit B without holder but company holder → company holder seated, although
   the role has `fallback_to_company = False`; no holder anywhere → request blocked with the
   unit named; naming a holder then `repair`/hourly retry seats them.
4. Employee with no value → company holder.
5. Frozen fact present on the request; merging the unit after submit still resolves (re-ask
   path) and never crashes.
6. Batch-style record (no single employee): preparer's unit is used (same rule as country).
7. Built-in grouping as the step's grouping: resolves on `division:<id>`, with the D4
   fallback.
8. `preview` rows per unit incl. cover and gap; `coverage_scan` flags only real gaps.
9. People & backups: a gap appears for (role, grouping) only once a route asks; `used_by`.
10. `archive_grouping` refuses while a draft/published step uses it.
11. Legacy: an existing `area` step and an existing `country` step resolve exactly as at
    the base commit (run the untouched existing suites: `test_people`, `test_routing`,
    `test_runtime`, `test_country_approver`, `test_p8_*`).
12. Translations present in every catalogue for each new string (by hand, GQ2).
13. (Chrome, flag on) build a route with the sentence; preview table; Try a person; publish;
    submit a request as an employee and see it land with the unit's holder; Name the people
    jump; an existing country step still opens with its editor. 1500 px + 390 px (GQ9),
    console clean.
14. (Chrome, flag off) picker identical to before, country tile present.

## 6. Deploy / verify

Modules: `biz_approval_workflow`, `pb_approval_config`, `pb_group` (version bumps; no data
migration). Tier `normal`. Ledger §5 rule 8. After release: versions ×5, flag off, the
hourly retry job still active once per DB, no new blocked requests caused by the upgrade
(count `state='blocked'` requests before and after on each DB).

## 7. Report back

As P1 §10, plus: the exact `who` shape written, the frozen-fact shape, and anything P4
(Workflow Studio filter, Learn, wording sweep, switching the flag on) must know.

## 8. Addendum after P2 (read `GROUPINGS_P2_REPORT.md` §1 and §6; these override the text above)

- **Step shape is fixed**: `who = {'mode': 'role', 'role': <key>, 'scope': 'grouping',
  'grouping': <pb.grouping id>}`. The P2 facade already reads exactly this (`_step_grouping`,
  `_role_groupings_in_use`, `_roles_in_use_by_division`, `_role_usage`): gaps, `used_by`
  chips and `other_gaps` need NO facade change — only confirm them with a real saved step
  (test 9). For the built-in grouping write its own id; its divisions then count.
- **The grid already promises cover**: a unit with no holder reads "Covered by <whole-company
  person>" for EVERY role. The engine must agree (`[unit key]` then `['']`, whatever
  `fallback_to_company` says) — test 3 is the proof; do not weaken it.
- **A unit nobody works in is never a gap** on the grid (P2 deviation 3). Make the picker's
  "This step would go to" table and `coverage_scan` agree: an unstaffed unit with no holder
  is shown quietly ("Nobody works here yet"), not as a rose gap.
- **"Name the people" jump / coverage "fix"**: the People tab opens a focused seat
  (`focus.scope_key`) on the built-in grouping. Extend `focus` with `grouping_id` and let the
  tab's `load()` honour it, so a `unit:` seat opens on the right grouping.
- **Put-away guard**: `_grouping_in_use` returns a list of plain sentences (P2 fills the
  People & backups entry) — APPEND one entry naming the routes that ask for the grouping.
- **Only group administrators can add a grouping** (GQ13). In the picker, do not offer an
  "add a grouping" shortcut to anybody else.
- **Flag reads are cached per process** (GQ6): restart the service after switching the flag
  on a clone; in tests set it through the helper the P1/P2 tests use.
- **Banner translation trap** (GQ10) and the other new ledger entries GQ10–GQ13 apply.
- Versions at start: `pb_approval_config` 19.0.1.12.0, `pb_group` 19.0.2.3.0.
- **Release**: P2's row is ready and unreleased. Release only inside the Sydney window
  (Mon–Fri 1:00 am–12:59 pm, weekends all day) and then take EVERY ready row in one release
  (ledger §5 rule 8). Outside the window: do not release, mark the P3 row ready and say so.
