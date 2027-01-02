# GROUPINGS P3 — report

Implemented by Opus, 11 December 2026. Spec: `GROUPINGS_P3_HANDOVER.md` (§8 addendum applied).
Ledger: `GROUPINGS_LEDGER.md` (GQ14–GQ21 added).

## 1. What was built

`biz_approval_workflow` 19.0.1.10.0 → **19.0.1.11.0**, `pb_approval_config` 19.0.1.12.0 →
**19.0.1.13.0**, `pb_group` 19.0.2.3.0 → **19.0.2.4.0**. No data migration. Everything new is
authored only while `pb_group.groupings` is on (off/absent in every live database); with it off the
facade answers byte-identically to the base commit (deep compare below).

| File | What |
|---|---|
| `biz_approval_workflow/models/chain_shim.py` | `GROUPING_PROVIDERS`, `register_grouping_provider`, helpers `grouping_enabled/exists/label/key_for/key_live/catalogue`, `step_grouping_ref(who)` (int ref or 0). No `pb_group` import |
| `biz_approval_workflow/models/definition.py` | validation `no_grouping` / `unknown_grouping` / `groupings_off`; decider token `role:<key>:grouping:<ref>`; `GROUPING_LABEL` "%(role)s · by %(grouping)s", `GROUPING_PHRASE` "the %(role)s for the person's %(grouping)s"; `who_label` / `route_labels` / `sentence` gain a `grouping_names` keyword (every other phrase unchanged) |
| `biz_approval_workflow/models/engine.py` | `_grouping_names`, `_grouping_unit_facts`, `_frozen_unit` (re-ask once for a merged-away unit), `_grouping_holder` (unit, then ALWAYS whole company — two `resolve` calls), `_resolve_grouping_step`, `_grouping_step_rows`, `_grouping_coverage_rows`; `submit` freezes the unit facts; role branch, `coverage_scan`, `_seat_added_members`, `summary`, `route_labels` route grouping steps through them |
| `biz_approval_workflow/models/workflow.py` | stored `summary` / `route_labels` pass the grouping phrases |
| `pb_approval_config/models/seed.py` | the provider (`enabled`/`exists` read the switch; `label`/`key_for`/`key_live`/`catalogue` never do) |
| `pb_approval_config/models/matrix_facade.py` | `get_workflow` + `groupings` (switch on only), `_route_groupings`; `save_draft` refuses a grouping step while off; `preview` freezes the example person's units (`_example_employee`); new RPCs `grouping_step_preview`, `grouping_try_options`; `check_coverage` syncs units, passes `grouping_id` / `note` on unit rows only; `_fix_for` adds `grouping_id`; `_diff` names groupings |
| `pb_approval_config/models/inbox_facade.py` | the Inbox facts table skips `approval_unit_keys` / `approval_unit_employee` (GQ17) |
| `pb_approval_config/static/src/js/{picker_drawer,sentence,builder,matrix_room,people_tab}.js`, `xml/{builder,matrix_room}.xml`, `scss/approval_matrix.scss` | picker sentence line, "This step would go to" per unit, Name the people, Try a person; country tile hidden for new steps; new role steps start on the whole company; JS mirror of both phrases; People & backups opens on the grouping (`focus.grouping_id`); coverage "Nobody works here yet" |
| `pb_group/models/pb_grouping.py` | `_route_phrase`, `_route_catalogue`, `_route_key_live`, `_routes_asking_for`; `_grouping_in_use` appends "Approval routes: …" |
| `pb_group/models/pb_group_room_groupings.py` | the put-away refusal joins its entries with "; " |
| i18n | by hand, all three markers: `pb_approval_config` pot + vi + id 20 msgids; `biz_approval_workflow` vi + id 4; `pb_group` pot + vi 4 (no id catalogue in `pb_group`) |
| `pb_approval_config/tests/test_groupings_route.py` (new) | handover cases 1–12 |

### The `who` shape written

```python
who = {'mode': 'role', 'role': 'budget', 'scope': 'grouping', 'grouping': 2}   # pb.grouping id, int
```
For the built-in grouping its own id is written; the unit keys are then `division:<id>`.

### The frozen-fact shape (on `biz.approval.request.facts`)

```python
'approval_unit_keys':     {'value': {'2': {'key': 'unit:1', 'label': 'Indonesia'}}},   # '' / '' = no unit
'approval_unit_employee': {'value': 5179},                                             # or False
```
Frozen in `submit` only when a step (any kind, notify included) looks at a grouping; the person is
`_country_route_employee` (the subject; a batch's preparer; else the submitter).

### Payload keys added

- `get_workflow` (switch on only): `groupings = [{id, name, phrase, icon, main, live}]`.
- `check_coverage` rows of a unit (only for routes with a grouping step): `grouping_id`, and
  `note` ("Nobody works here yet.") for a unit nobody works in; issue `fix` gains `grouping_id`.
- `preview` / engine issue for a grouping step: `fixes[0].grouping_id`.
- New RPCs: `grouping_step_preview(company_id, who, employee_id=None)` →
  `{rows: [{key, unit, people, via: 'unit'|'company'|'gap'|'empty', user_ids, who}], person:
  {name, unit, to, via, stops, msg} | None, grouping_id, can_add_grouping}`;
  `grouping_try_options(company_id, term)` → `[{id, name, title}]` (12, active people of the company).
- Matrix room `openPeople(role, scope, groupingId)` → People tab `focus.grouping_id`.

### Deviations from the handover (and why)

1. **Picker words.** Mock-up: "The [HR lead ▾] for [the person's … ▾]". Built: "[HR lead ▾]
   [for the person's country of work ▾]" — each choice carries its own "for" and there is no loose
   "The", because standalone words around a select cannot be translated or re-ordered (GQ14).
   Choices: "for the whole company", one "for the person's <phrase>" per live grouping, and
   "for its part of the business (as set up before)" only for a step that already has it.
2. **Chip / step-card words** are "Budget holder · by country of work" (same shape as today's
   "Budget holder · whole company"); the route SENTENCE says "the Budget holder for the person's
   country of work". The handover asked for "the <role> for the person's <label>" from `who_label`;
   that reads badly as a chip and `who_label` is also the chip text. Both builders (Python and JS)
   carry both templates word for word; a test compares them.
3. **Extra validation code `groupings_off`** ("Groupings are not switched on, so this step cannot
   look at one. Choose another way.") instead of reusing "That grouping was put away" for the
   switch-off case, which would have been untrue. Plus `save_draft` refuses outright while off.
4. **Fifth and sixth provider callables**: `enabled(env)` (authoring switch) and
   `key_live(env, ref, key)` (needed to detect a merged-away frozen unit without computing a whole
   catalogue). `catalogue` also returns the "people in no unit" row (`key ''`) when there are any.
5. **Frozen facts wrapped in `{'value': …}`** like every other fact, so `D.fact_value` reads them,
   and a second fact `approval_unit_employee` keeps the person for the re-ask path.
6. **Inbox facts table hides the two new facts** (the handover's non-goals list the Inbox, but
   without this a reviewer would see a Python dict printed in the request drawer, GQ17).
7. **Grouping phrase in the reader's language** while the grouping still carries its field's
   English label (found on the local Vietnamese walk, GQ19): "theo quốc gia làm việc của người
   đó" instead of "theo country of work".
8. **Coverage**: a grouping step is checked once per UNIT (in extra rows carrying `grouping_id`),
   not again inside every adapter scope row, because it does not depend on where the request was
   scoped. It is checked if it is included in at least one adapter scope.
9. **Builder "Try an example" panel** got no person chooser: the example uses the reader's own
   employee record (or the country sample) for grouping steps; "Try a person" lives in the picker,
   as in the mock-up. The facade `preview` does accept `employee_id`.
10. **Picker shows "Who holds it today" only for whole-company / old steps**; for a grouping step
    the per-unit table replaces it, and the note reads "Where a unit has nobody, the whole-company
    person covers it."

## 2. Tests

| # | Case | Result |
|---|---|---|
| 1 | no `grouping` / text ref → `no_grouping`; 999999, a draft grouping, a put-away grouping → `unknown_grouping`; live → valid; two steps of one role on two groupings are two deciders; switch off → `groupings_off`, `get_workflow` has no `groupings`, `save_draft` refuses | pass |
| 2 | engine `summary` "After it is sent in, the Budget holder for the person's DEMO Region gives final approval."; chip "Budget holder · by DEMO Region"; plain name lower-cased; built-in "department"; vi reader gets "quốc gia làm việc" for an untouched "Country of work", a typed name kept; company chip unchanged; the JS file carries the same two templates and fallback | pass |
| 3 | unit holder seated; South with no holder → whole-company holder although `budget` has `fallback_to_company = False` (seat says "whole-company cover"); nobody anywhere → blocked, reason names "South", no seat; holder named on South → hourly re-try moves it and seats them | pass |
| 4 | employee with no value → frozen `{'key': '', 'label': ''}` → whole-company holder | pass |
| 5 | frozen `unit:<North>` + `approval_unit_employee`; North merged into South after submit; re-try re-asks and seats South's holder; a missing employee id and a malformed fact return no unit, never raise | pass |
| 6 | several subjects → submitter's (preparer's) unit; one subject → that subject's unit; a route without grouping steps freezes nothing | pass |
| 7 | built-in grouping: frozen `division:<id>` + division name, division holder seated, outside the division → whole-company holder; published summary says "the person's department" | pass |
| 8 | `grouping_step_preview`: North `unit` (headcount 2), South/East/no-value `company`; Try a person → holder; whole company emptied → South `gap`, East (nobody works there) `empty`, no-value `gap`, Try a person in South `stops` naming South. `check_coverage`: South issue with fix `{assign, budget, unit:<South>, grouping_id}`, North none, East none + note; non-unit rows keep exactly today's keys. `preview` with `employee_id` → unit holder / `person_missing` with `budget|unit:<South>` + `grouping_id` | pass |
| 9 | People & backups on the grouping: South `empty` before; after a draft route asks, `gap` and `used_by` has `{name: 'DEMO Time off', scope: 'grouping', grouping_id}` | pass |
| 10 | `archive_grouping` refuses while a draft step asks ("Approval routes: DEMO Expenses"); after the step looks at the whole company it is put away | pass |
| 11 | an `area` step still asks with the request's scope keys (fix arg `budget|division:<id>`, no `grouping_id`); a `company` step resolves as before. Plus the untouched suites (`test_people`, `test_routing`, `test_runtime`, `test_country_approver`, `test_p8_*`, all of `biz_approval_workflow`) — no new failure | pass |
| 12 | every new msgid in `.pot`, `vi_VN.po`, `id_ID.po` (where the module has one) with `#. module:`, `#. odoo-javascript`/`#. odoo-python`, `#: code:addons/…`, translated, no "Odoo" in a msgstr; all seven touched catalogues parse | pass |
| 13 | Chrome, switch on — see §3 | pass |
| 14 | Chrome, switch off — see §3 | pass |

**Suite totals** (local, fresh copies of `tf2_p7_walk`, `biz_approval_workflow` + `pb_approval_config`
+ `pb_group`): base commit `651a449d1` **5 failed + 1 error of 335** (119 / 223 / 73); P3 **the same
5 failed + 1 error of 347** (119 / 237 / 73). The six are the GQ3 set (seed re-run counts, two
hard-coded colours, three Vietnamese catalogue checks, the inbox `test_u10` error); their full
assertion messages hash identically on both commits, so no new msgid is missing from those checks.
The first P3 run found two bugs of my own (a `dict(**)` with integer keys in `_diff`, a test using
`env.with_company`); fixed, and the 23 grouping tests (12 P3 + 11 P2) re-run green before the
final full run.

**Switch-off deep compare**: with the switch absent, `get_workflow`, `preview`, `check_coverage`,
`publication_preview`, engine `summary` / `route_labels` for all 40 routes, and `get_people` for all
3 companies were dumped as JSON on the base commit and on P3 (same data): identical except the ids
of the drafts each run created (`version_id`).

## 3. Chrome

Headless Chrome over CDP from Node 24 (GQ9), console listener on every page (errors, warnings,
exceptions): **no console message on any page**.

- **Local, switch on, 1500 px EN** (`grp3_ui`, copy of `tf2_p7_walk`, Country of work Indonesia 8 /
  Singapore 1 / Vietnam 3 / 18 with none; Budget holder: Indonesia → DEMO approver, whole company →
  DEMO P7 Walk admin VI): Other request → People → picker: tiles without "Choose by country of
  work", "Somebody's responsibility — The right person for each unit."; "[Budget holder] [for the
  person's country of work]" → table "Indonesia · 8 → DEMO approver / Singapore · 1, Vietnam · 3,
  No country of work · 18 → DEMO P7 Walk admin VI — whole-company cover"; Try a person "Budi" →
  "Budi Santoso's request goes to DEMO approver (Budget holder for Indonesia)."; Use this → sentence
  "After it is sent in, the Budget holder for the person's country of work gives final approval.",
  chip "Budget holder · by country of work"; Review → Check them all: five rows ready; Publish with
  the two confirmations → "Published."; **an employee (Budi, Indonesia) sent a request in → seat
  DEMO approver, "Budget holder for Indonesia"**, frozen `{"2": {"key": "unit:1", "label":
  "Indonesia"}}`; Name the people → People & backups split by Country of work (headers Whole company
  / Indonesia · 8 / Singapore · 1 / Vietnam · 3). Leave route with an existing country step: chip
  "Approver by country of work", the country tile shown selected, its editor (Vietnam → DEMO P7 Walk
  admin VI) intact; switching that step to a responsibility starts on "for the whole company".
- **Local 390 px EN, 1500 + 390 px VI**: no element past the screen edge (scroll width = viewport),
  "Try a person" fields stack; Vietnamese throughout ("theo quốc gia làm việc của người đó",
  "Không có ai — yêu cầu sẽ bị dừng", "Yêu cầu của Budi Santoso sẽ đến DEMO approver (Người giữ ngân
  sách của Indonesia)."). The first VI run showed "theo country of work" → deviation 7 / GQ19, fixed
  and re-walked. The hero sentence after a save stays English (pre-existing, GQ20).
- **Local, switch off** (set through the ORM, service restarted, GQ6): `get_workflow` keys exactly
  today's; picker shows "Choose by country of work", the old sub-line "Best for whole batches — the
  right person per part of the business.", "Responsibility" + "Taken from" selects, no sentence line,
  1500 and 390 px; **the route published while on still resolves** (Budi's second request → DEMO
  approver).
- **Server clone** (`claude_clone` from p0clone, commit `da77bdccf`, `ops/claude_clone.sh`):
  upgrade 0 ERROR/CRITICAL; versions 19.0.1.11.0 / 19.0.1.13.0 / 19.0.2.4.0; switch absent; 2
  blocked requests (inherited from p0clone). Clone-only DEMO fixtures (two DEMO admins EN/VI,
  countries on 8 employees, Budget holder for Vietnam only), switch on + restart: EN 1500 — table
  "Indonesia · 4, Singapore · 1, No country of work · 4 → Nobody — requests would stop / Vietnam · 3
  → DEMO P3 Admin", Try a person → Vietnam holder; coverage issues only on Indonesia, Singapore and
  the no-value row (whole company empty), publish warnings `coverage_gap:unit:1`, `unit:2`,
  `company`; VI 390 — all Vietnamese, no sideways scroll; switch off + restart → old picker, today's
  payload keys. Clone dropped (service inactive, database gone, `/tmp/claude-clone` removed); local
  server stopped, local copies dropped, screenshots deleted.

## 4. Release

**Not released.** Work finished at 1:10 pm Sydney on Friday, after the 12:59 pm close of the release
window. PENDING row added and marked **ready** (tier `normal`; modules `biz_approval_workflow`,
`pb_approval_config`, `pb_group`; five databases). The P2 row is also still ready; the next releaser
in a window takes both (and any other ready row) in one combined release. After release (handover
§6): versions on five databases, switch still absent, the hourly re-try job active once per
database, and the count of `state='blocked'` requests before and after on each database (no new
blocked requests caused by the upgrade).

## 5. Commits on 19.1

- `da77bdccf` GROUPINGS P3: a route step looks at one grouping (flag off)
- GROUPINGS P3: report, ledger GQ19–GQ21 and the pending row — see git log

## 6. For P4

- **Workflow Studio route words** (`pb_lifecycle/models/workflow_route_words.py` `_who_words`) do
  not know grouping steps: a grouping step reads "Budget holder for this area" there. Add the
  `scope == 'grouping'` branch using `engine._grouping_names(definition)`.
- **Workflow Studio "Only for matching records"** filter by grouping (D6): units come from
  `pb.grouping.scope_options()`; a person's unit from `scope_key_for(employee)` (may create a unit).
- **Wording sweep**: the old Divisions card ("division" on screens); route validation messages and
  the stored route sentence are English-only (GQ15, GQ20) — a facade-side translation by error
  code / a translated server sentence; the P2 "Split by" pills show the stored grouping name
  (GQ19); the coverage note "Nobody works here yet." and the picker's "Nobody works here yet"
  differ only by the full stop (two msgids, both translated).
- **Learn**: lessons/anchors for the picker sentence line, the per-unit table, Try a person and
  Name the people (`.pbam-say`, `.pbam-unittab`, `.pbam-try`, `.pbam-unitacts`).
- **Switching the flag on**: a migration `set_param('pb_group.groupings', '1')`; nothing else is
  needed for routes. After it, new role steps start on "for the whole company" and the country tile
  disappears for new steps. If the switch is ever turned OFF again while a draft has a grouping step,
  that draft cannot be saved until the step changes (the old picker shows it as "The part of the
  business the request came from" and its chip as "… · by unit"); published routes keep working.
- **Stored words**: renaming a grouping does not refresh a saved route's sentence until the next
  save (GQ18). The frozen unit `label` on requests keeps the name at submit time (by design).
- `who.grouping` must be an `int` (`step_grouping_ref` is strict); the P2 facade reader
  (`_step_grouping`) also accepts a digit string.
