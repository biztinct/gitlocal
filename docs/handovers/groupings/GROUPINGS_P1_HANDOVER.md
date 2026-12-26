# GROUPINGS P1 — the groupings themselves, and the screen that sets them up

Read `GROUPINGS_LEDGER.md` (same folder) first: decisions D1–D7, architecture §3, standing
rules §5 and platform facts §6 are binding and are not repeated here. Visual + wording
reference: `docs/design/groupings-poc.html`, tab 2 ("Set up groupings") and its "Add a
grouping" flow.

## 1. Scope

Build, inside `pb_group`, behind the flag `pb_group.groupings` (default OFF):

1. Models `pb.grouping`, `pb.grouping.unit`, `pb.grouping.value` + the built-in grouping.
2. The resolver API that P2–P4 consume.
3. Facade methods on `pb.group.room`.
4. A **Groupings** card on Settings › Group, and an **Add / edit a grouping** guided studio.

### Binding non-goals (do not do these in P1)

- No change to approvals, the engine, Workflow Studio, or any other module's behaviour.
- No change to `pb.division`, `pb.division.link`, the existing Divisions card, its drawers,
  its strings or its `data-coach="gp-divisions"` anchor (P4 rewords it together with Learn).
- No "Make main" action (D7). No two-field groupings. No dated unit membership.
- No conversion of anything existing. No data written on upgrade except the one built-in
  grouping row.
- With the flag off the Group screen must render exactly as today (the room payload may
  carry new keys, the template must not show anything new).

## 2. Verified plumbing (do not re-derive)

- `pb_group/__manifest__.py`: version `19.0.2.1.5` (:37); depends `base, hr, mail, pb_hub,
  pb_import_kit, pb_settings, biz_approval_workflow` (:42-51); data list (:52-58);
  `web.assets_backend` in exact order scss/group_room.scss, js/group_room.js,
  js/group_palette.js, xml/group_room.xml (:59-67). `tests/test_static_contract.py:144-158`
  asserts the asset list equals the files on disk in that exact order — update the test when
  you add files.
- Migrations precedent: `pb_group/migrations/19.0.2.1.0/post-fx_route.py`; `hooks.py`
  `post_init_hook` does the same seeding on install. Both idempotent. Clone this pair.
- Facade: `pb.group.room` is an `AbstractModel` inheriting `pb.group.scoped`
  (`pb_group/models/pb_group_room.py:65-70`). Gates: `_can_read` (:82-89), `_can_write`
  (:92-96), `_require_write` (:99-104, raises `AccessError`), `_safe(fn, default)` (:74-79).
  `get_room()` (:107-207) returns `allowed: False` instead of raising for a reader without
  access (:110-120). Every write method calls `_require_write` and returns `get_room()`
  (precedent: `create_division` :851, `update_division` :864, `archive_division` :884).
  Company scope used for counts: `scope_ids` at :129-134 (group members, else the reader's
  companies), then `_visible_companies`.
- Front end: component `PbGroupRoom` (`pb_group/static/src/js/group_room.js:85`), template
  `pb_group.PbGroupRoom`; RPC `this.orm.call("pb.group.room", method, args)` (:179, :225);
  `_write(method, args, done, inline)` (:241-253) + `_msg` (:207-213) is the error path;
  state keys at :108-145. Divisions card `group_room.xml:242-315`. Class prefix `grp-`
  (+ `.pbim-*` kit); the static-contract test rejects any other class prefix, any hex colour
  that is not a kit token, `not` in template expressions, JS globals in templates, adjacent
  string literals, an element with both `t-att-class` and `t-attf-class`
  (`tests/test_static_contract.py:241-348`).
- Embedded in Settings via `pb_settings/static/src/js/settings_inplace.js:164-166,229,259`
  (props `embedded`, `inSettings`; the template hides its own header at
  `group_room.xml:54`).
- Guided studio shell: `pb_guided_studio` (19.0.1.9.3; depends `web, pb_import_kit,
  pb_hub`): `GuidedStudio` + `useGuidedStudio` in `static/src/js/guided_studio.js` (:31,
  :206), parts in `parts.js` (`GsChoiceTiles`, `GsExample`, `GsChecklist`, `GsField`,
  `GsDone`…), `GsListEditor` in `list_editor.js`. Layout and rules:
  `docs/design/GUIDED_STUDIO_STANDARD.md`. Read how `pb_leave_setup` mounts it and clone
  that. `pb_group` does not depend on `pb_guided_studio` yet — add the dependency.
- Security precedent (`pb_group/security/ir.model.access.csv:5-10`): user read-only; group
  admin (`pb_group.group_group_admin`) read/write/create; system full. No record rule on
  `pb.division` (comment at `pb_group_security.xml:75-81`) — groupings are tenant-wide too.
- Tests: `TransactionCase`, tagged `post_install, -at_install` (`tests/test_group.py:176`).
  `tests/test_tidy2_vietnamese.py` + `test_p7_visibility.py:314-381` require: every msgid in
  the `.pot` is translated in `vi_VN.po`, no empty msgstr, all three comment markers.

## 3. Data model

```
pb.grouping            _order = 'sequence, id'
  name        Char required            # "Country of work" — user-editable
  kind        Selection field|division  required, default 'field'
  field_name  Char                      # hr.employee field; required when kind='field'
  state       Selection draft|live      default 'draft'   # studio drafts save themselves
  sequence    Integer default 10
  active      Boolean default True
  unit_ids    One2many pb.grouping.unit
  SQL/py constraints: one ACTIVE LIVE grouping per field_name; exactly one kind='division'
  row ever (the built-in); the built-in can be renamed but not archived/deleted/re-kinded.

pb.grouping.unit       _order = 'sequence, name, id'
  grouping_id Many2one required ondelete=cascade index
  name        Char required            # user-editable
  sequence    Integer
  active      Boolean default True
  value_ids   One2many pb.grouping.value

pb.grouping.value      # one row per distinct employee-field value seen for a grouping
  grouping_id Many2one required ondelete=cascade index
  unit_id     Many2one pb.grouping.unit required ondelete=restrict index
  key         Char required            # canonical value key (see below)
  label       Char                     # cached display label, refreshed on sync
  unique(grouping_id, key)
```

**Canonical value key** (`pb.grouping._value_key(field, raw)`): many2one → `str(id)`;
selection → the stored key; char → `fold(value.strip())` (reuse `fold` from
`pb_division.py:44`; label = first-seen original spelling); empty/False → `''` = "no value"
(never stored as a row). Allowed field types in v1: `many2one`, `selection`, `char` only.

**The built-in grouping** (kind `division`): created once by `post_init_hook` AND a
`migrations/<new version>/post-*.py` (idempotent), `name='Departments'`, `state='live'`,
`sequence=1`. It has NO unit/value rows; its units are the active `pb.division` records.

## 4. Resolver API on `pb.grouping` (public — P2–P4 depend on these exact names)

| Method | Contract |
|---|---|
| `_field_catalogue()` (`@api.model`) | The fields a tenant may split by, in this order, each only if present in `env['hr.employee']._fields` and of an allowed type: `payroll_country` (label "Country of work", icon `globe`), `company_id` ("Company", `building`), `work_location_id` ("Work site", `compass`), `employee_type` ("Employment type", `briefcase`), `job_id` ("Job position"), then every Form-builder employee field (ledger §6) of an allowed type with its own label and `custom: True`. **`department_id` is deliberately NOT offered** — the built-in grouping is the department-based one. Returns `[{'field','label','hint','icon','custom'}]`. Labels/hints go through `_()` inside the method (GR58/59). Check each icon exists in the `ic()` set; pick an existing one otherwise. |
| `_employee_domain()` | Active employees of the companies in scope (clone the scope used for division counts, GR11/GR27). |
| `_headcounts()` | `{key: people}` for this grouping's field via ONE `sudo()._read_group`, plus `''` for no value. For kind `division` delegate to `pb.division._heads_by_division`. Counts only — never return employee records from sudo. |
| `sync_units()` | For kind `field`: create a `pb.grouping.value` + its own new unit (named by the label) for every key that has people and no value row; refresh cached labels. Never deletes, never moves an existing value, never renames a unit. Idempotent. Called by `get_room`, by create/update, and by a daily `ir.cron` (`noupdate`, runs for live groupings). |
| `unit_for(employee)` | kind `field`: the unit holding the employee's value, creating value+unit on the fly (sudo) when the value is new; empty recordset for no value. |
| `scope_key_for(employee, on_date=None)` | `'unit:<id>'`, or `'division:<id>'` for the built-in (via `pb.division.division_for(employee.department_id, on_date)`), or `''`. Accepts an empty employee → `''`. |
| `scope_options()` | `[{'key','label','people'}]` for the live units, in unit order (built-in: active divisions). |
| `unit_label(scope_key)` (`@api.model`) | Display name for a `unit:<id>` / `division:<id>` key, `''` if gone. |

`ensure_one()` where a single grouping is implied. No method may raise for a deleted field
(a Form-builder field can be removed): treat as "no value for everybody" and surface
`field_missing: True` in the payload.

## 5. Facade (`pb.group.room`)

`get_room()` gains (computed through `_safe`, empty when the flag is off or no read access):

```
'groupings_on': bool,
'groupings': [{
   'id', 'name', 'kind', 'field', 'field_label', 'icon', 'main' (kind=='division'),
   'state', 'field_missing',
   'units': [{'id', 'key', 'name', 'people', 'values': [{'key','label','people'}]}],
   'no_value': int,            # people with no value / not in any division
}],                            # live ones only, built-in first
'grouping_fields': [{'field','label','hint','icon','custom','values': int,'blank': int,
                     'taken': bool}],      # catalogue + live counts; taken = already used
'grouping_draft': {...} | None,  # the reader's unfinished draft, same shape, if any
```

New RPC methods (all `_require_write`, all return `get_room()` unless stated, all refuse
with a plain-words `UserError` when the flag is off):

| Method | Behaviour |
|---|---|
| `start_grouping(field_name)` | Create (or re-aim) the reader's draft for that field, `sync_units()`, return room. Refuse a field that is taken or not in the catalogue. |
| `rename_grouping(grouping_id, name)` | Also allowed on the built-in. |
| `rename_unit(unit_id, name)` | Not for built-in units (those are divisions — edited on the existing card). |
| `merge_units(grouping_id, unit_ids)` | Move every value of the others into the first; archive the emptied units; the kept unit is renamed to the names joined with " + " ONLY if it still carries its auto name. ≥2 units, same grouping. |
| `split_unit(unit_id)` | Every value but the first gets a new unit named by its label. |
| `publish_grouping(grouping_id)` | draft → live. Refuse with zero units. |
| `archive_grouping(grouping_id)` | Put away a live field grouping. Leave a clearly marked hook `_grouping_in_use(grouping)` returning `[]` in P1 (P2 fills it and makes this refuse while a responsibility or route uses it). Never for the built-in. |
| `discard_grouping_draft(grouping_id)` | Delete a draft. |
| `try_grouping_person(grouping_id, employee_id)` | Read gate only; returns `{'employee','unit'}` (unit name or `''`). |
| `grouping_people(term)` | Read gate only; up to 8 active employees in scope matching the name: `[{'id','name','sub'}]` for the "Try a person" picker. If the room already has an employee search RPC, reuse it instead. |

## 6. Screen

**Groupings card** (only when `room.groupings_on`), placed directly ABOVE the Divisions card,
same card chrome as its neighbours: title "Groupings", one line "Ways to split your people
into units. Approvals and workflows pick the one they need.", primary button "Add a
grouping". One tile per live grouping: icon + name, a "Main" chip on the built-in (tooltip
"Used for board reports and who sees what"), "Split by <field label>" (built-in: "Split by
department"), unit chips with headcounts (cap at 8 + "and N more"), an amber "No value N"
chip when `no_value` > 0, and "Edit units" (built-in: scrolls to / highlights the existing
Divisions card instead). Below: up to two suggestion rows from untaken catalogue fields
("Work site — 6 units ready, everyone placed" + "Add"). A resumable draft shows as a tile
"Unfinished — continue".

**Add / edit a grouping** = guided studio (standard §5 rule 5), three steps:

1. **"What splits your people?"** — choice tiles from `grouping_fields`: label, one-line
   hint, chips "<n> values", and either green "Everyone has one" or amber "<n> people
   blank"; "Your field" chip on custom fields; taken fields shown disabled with "Already a
   grouping".
2. **"The units"** — one row per unit: tick box, editable name, the merged values as chips
   when more than one (+ "Split"), headcount. Toolbar "Merge ticked (n)" enabled at ≥2.
   A dashed last row "No value — <n> people — covered by the whole-company person". One
   small line: "A new <field label> on an employee record becomes a new unit by itself."
3. **"Check and name it"** — name field, unit chips, and the side "Try it" card: pick a
   person → "<name> is in <unit>" / "…is in no unit — the whole-company person covers them".
   Primary button "Create grouping" (edit mode: "Save").

Side column per the standard: a "so far" card (field, number of units, people placed) and
the dark "Try it" card backed by `try_grouping_person` (real server answer, never computed
in JS). Editing a live grouping opens the same studio at step 2. Escape/close keeps the
draft. Refusals show inline (GR12).

Empty/edge states to implement: no catalogue field left ("Every field already has a
grouping"); a field with a single value (allowed, one unit); >60 values (list scrolls,
search box on step 2); `field_missing` (tile shows "This field was removed" + "Put away").

Wording is fixed by the mock-up where it exists; keep everything else as short. All new
strings in `.pot` + `vi_VN.po`, translated (ledger §5 rule 6).

## 7. Safety rails

- Flag off ⇒ zero visual change and all new RPCs refuse. Prove it with a test and in Chrome.
- All counting under `sudo()` returns numbers and labels only (some fields are HR-only).
- `sync_units` and `unit_for` must be safe under concurrent calls: rely on
  `unique(grouping_id, key)` and catch the integrity error with a savepoint, then re-read.
- No `unlink` of units that could later carry responsibilities: merging archives.
- Upgrade writes only the built-in grouping row. Verify row counts of `pb_division`,
  `pb_division_link` are unchanged by the upgrade.

## 8. Numbered test cases (Python unless marked)

1. Built-in grouping exists once after install and after a second upgrade; cannot be
   archived, deleted or re-kinded; can be renamed.
2. `_field_catalogue` lists only present, allowed-type fields; excludes `department_id`;
   includes a Form-builder style manual selection field created in the test (`x_pbfs_…`).
3. `start_grouping('company_id')` → draft with one unit per company that has people; counts
   equal an independent `search_count`.
4. `_value_key`: many2one / selection / char (accents + case fold to one key, first spelling
   kept as label) / empty.
5. `sync_units` idempotent; a new value appearing later gets its own unit; existing merges
   untouched; nothing deleted when a value loses its last person.
6. `merge_units` moves values, archives emptied units, auto-name rule; `split_unit` reverses.
7. `scope_key_for`: field grouping → `unit:<id>`; merged values share one key; no value →
   `''`; built-in → `division:<id>` equal to `division_for(department)`; empty employee → `''`.
8. `unit_for` creates the unit for a brand-new value; second call returns the same unit.
9. One live grouping per field (second publish refused with a plain sentence).
10. Flag off: `get_room()['groupings_on']` False and `groupings == []`; write RPCs refuse.
11. Access: a user without `group_group_admin` cannot call the write RPCs; read payload obeys
    `_can_read`.
12. Removed field: payload carries `field_missing`, nothing raises.
13. Static contract + Vietnamese tests pass with the new files and strings.
14. (Chrome, flag ON on the test DB) Create a grouping on a field with ≥3 values, merge two,
    rename, try a person, create; reload → persisted; edit → split; put away. Console clean;
    1500 px and 390 px.
15. (Chrome, flag OFF) Group screen pixel-equivalent to before; Divisions card works
    (open a division drawer, attach drawer opens).
16. (Chrome, as a non-admin HR user) card visible read-only or hidden consistently with the
    Divisions card's behaviour for that user; no write buttons.

## 9. Deploy / verify

- Bump `pb_group` version (minor), add the migration folder for the new version, add
  `pb_guided_studio` to depends. Modules to release: `pb_group` (+ `pb_guided_studio` only
  if you had to change it — prefer not to).
- Tier `risky` is not needed (no existing data changes); use `normal`. Follow ledger §5
  rule 8. On every database after release: version matches, built-in row exists once,
  `pb_division`/`pb_division_link` counts unchanged, flag absent/off, Group screen unchanged.
- To exercise the feature on a clone: `ir.config_parameter` `pb_group.groupings` = `1`.

## 10. Report back

1. What was built, file list, and every deviation from this handover with the reason.
2. Test results: each numbered case pass/fail; suite totals vs the base commit.
3. Chrome results (cases 14–16), both widths, console.
4. Release: run id, Sydney time, result, versions per DB — or why not released and the
   PENDING row state.
5. Commits pushed to 19.1.
6. New gotchas, written into `GROUPINGS_LEDGER.md` §7 as `GQ<n>`.
7. Anything P2 (approvals) must know that differs from ledger §3–4.
