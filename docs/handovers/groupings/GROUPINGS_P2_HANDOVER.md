# GROUPINGS P2 — name the people per unit (Approvals › People & backups)

Read `GROUPINGS_LEDGER.md` first (decisions, architecture, standing rules §5, facts §6, GQ
entries) and `GROUPINGS_P1_REPORT.md` (what P1 really built; where it differs from the
ledger, the report wins). Visual + wording reference: `docs/design/groupings-poc.html`,
tab 3 ("Name the people").

## 1. Scope

Behind the flag `pb_group.groupings` (still OFF in production):

1. People & backups gets a **"Split by"** switcher: the grid's columns are "Whole company" +
   the units of the chosen grouping. Default = the built-in grouping (today's columns).
2. A responsibility can be held on a unit: `biz.approval.responsibility.scope_key =
   'unit:<id>'`, written through the existing `set_responsibility` / `clear_responsibility`.
3. Warnings follow owner decision D4: an empty box is a gap only where a route in use would
   really stop.
4. Groupings stay consistent with their holders: merging/putting away units that carry
   holders is handled, not left dangling.

### Binding non-goals

- No engine change, no step-picker change, no route can ask for a unit yet (that is P3). So
  a holder named on a `unit:` key has NO runtime effect in P2 — expected.
- No change to the spreadsheet import, the Inbox, bindings/"Applies to", or cover logic.
- No change at all when the flag is off: `get_people()` without a grouping argument must
  return exactly today's payload (add keys only when the flag is on), and gap counting with
  the flag off stays byte-identical.
- Do not touch `fallback_to_company` on any role, nor `responsibility.resolve`.

## 2. Verified plumbing (do not re-derive)

- `biz.approval.responsibility` (`biz_approval_workflow/models/responsibility.py:21-42`):
  `company_id, role_id, role_key, scope_key (Char, default ''), scope_label, user_id,
  backup_user_id, pool_user_ids, date_from, date_to, active, note`. Only constraint:
  `_check_no_overlap` (:121-144) — same company + role + `scope_key`, overlapping dates,
  non-pool. `scope_key` is an opaque string to the engine (ledger AM2/AM89).
- `resolve(company, role, scope_keys, on_date)` (:165-199): appends `''` when
  `role.fallback_to_company`, else strips `''` unless it is the only key (AM7).
- Facade `pb_approval_config/models/matrix_facade.py`:
  - `get_people` (:843-927): `scopes` = company + division options (:848-854);
    `roles[] = {key,name,description,rule,pool,cells[]}`; cell `{scope_key,label,state
    (held|pool|empty|inherited|gap),text}` + seat fields from `_seat_payload` (:949-983);
    also `gaps[]`, `delegations`, `can_config`.
  - Gap counting: company-wide empty seat counts only if the role is in `_roles_in_use`
    (:887; `_roles_in_use` :929-947 reads `role` steps of draft/published versions); a
    divisional empty seat for a no-fallback role counts for EVERY role × division, no in-use
    filter (:900-905).
  - `_approval_scope_options` (:524-561), `SCOPE_ORDER = ['scheme','division']` (:49),
    `scope_key_for` (:563-574).
  - `set_responsibility(company_id, role_key, scope_key, user_id, backup_user_id=None,
    date_from=None, note=None, pool_user_ids=None)` (:999);
    `clear_responsibility(company_id, role_key, scope_key)` (:1115).
- UI: template `pb_approval_config.PeopleTab` (`static/src/xml/people.xml:17`), component
  `static/src/js/people_tab.js:29-30`; banner "N assignments need an approver" =
  `gaps.length` (`people.xml:33-36`); Left/Right + range scroller (`people.xml:60-68`,
  `people_tab.js:60-94`); column headers from `data.scopes` (`people.xml:74-75`); assign
  drawer `people.xml:203-256`; cover drawer :259-316.
- Scope resolver registry: `biz_approval_workflow/models/chain_shim.py:56-60,160-169`;
  division registration `pb_approval_config/models/seed.py:50-81`.
- Tests: `pb_approval_config/tests/common.py` `MatrixCase` (company "AM Alpha", users
  boss/officer/hr/fin/asker, helpers `as_admin`, `hold(role, user, scope_key, backup)`,
  `seeded_workflow`, `ask`). Static contract: class prefixes `pbam-`/`pbim-`, kit colours,
  no `not` in templates, no `env.company` in facades.
- Translations: the module ships `vi_VN.po`, `id_ID.po` and a STALE `.pot` (GQ2) — add every
  new msgid to all three by hand, with the three comment markers.
- Known red tests at base (GQ3) — compare against the base commit.

## 3. Design

### 3.1 Facade

- `get_people(company_id=None, grouping_id=None)` (keep the existing positional signature
  working; add `grouping_id` as a keyword). When the flag is on the payload gains
  `groupings: [{id, name, icon, main}]` (live ones, built-in first) and `grouping_id` (the
  one shown). `scopes` = company + `pb.grouping.scope_options()` of the chosen grouping.
  For the built-in grouping the columns, keys (`division:<id>`), visibility filtering and
  cell states are exactly today's code path.
- Cells of a NON-built-in grouping (`unit:<id>`):
  - holder on the unit → `held` / `pool`;
  - none, and a whole-company holder exists → `inherited` ("Covered by <name>") — for every
    role, whatever `fallback_to_company` says (D4; P3 makes the engine agree for
    grouping-scoped steps);
  - none, no whole-company holder, and the pair (role, grouping) is asked for by a draft or
    published route → `gap`;
  - otherwise → `empty` ("Nobody · not used yet").
- Add `_role_groupings_in_use(company)` → set of `(role_key, grouping_id)` read from `role`
  steps whose `who.scope == 'grouping'` (P3 writes `who.grouping = <id>`; in P2 the set is
  simply empty — implement the reader now against that shape so P3 needs no facade change).
- With the flag ON, the built-in grid's divisional gap rule becomes: a no-fallback role's
  empty division counts only if that role is in `_roles_in_use` (same filter the company
  column already has). With the flag OFF: untouched.
- Each `roles[]` row gains `used_by: [{name, scope: 'grouping'|'company'|'area'}]` (route
  names using the role, for the small "Time off · by country of work" chips) when the flag
  is on.
- `set_responsibility` / `clear_responsibility`: accept `unit:<id>`; validate the unit
  exists, is active and belongs to a live grouping (plain-words `UserError` otherwise);
  `scope_label` = `pb.grouping.unit_label(key)`.

### 3.2 Keeping groupings and holders consistent (in `pb_group`)

`pb_group` already depends on `biz_approval_workflow`, so it may read
`biz.approval.responsibility` directly.

- Fill `_grouping_in_use(grouping)` (P1 left it returning `[]`): active responsibility rows
  whose `scope_key` is one of the grouping's unit keys → list of plain sentences.
  `archive_grouping` refuses while non-empty ("3 people are named on units of this grouping.
  Remove them first.").
- `merge_units`: rows on absorbed units are re-keyed to the kept unit (update `scope_key`
  and `scope_label`). If a role would end up with two overlapping non-pool holders, refuse
  BEFORE changing anything, naming both units and the responsibility.
- `split_unit`: holders stay on the kept unit.
- `rename_unit`: refresh `scope_label` on its rows.

### 3.3 Screen

- A "Split by" row above the grid: one pill per grouping (icon + name; the shown one
  highlighted) and a dashed "New grouping" pill that opens Settings › Group. Only when the
  flag is on and there is more than the built-in to choose, or always when on — your call,
  prefer always (it teaches the feature).
- Headers: "Whole company", then each unit with its headcount.
- Cell buttons and wording as today ("Change", "Give it its own", "Name somebody", "Needs a
  person"), plus the new quiet state "Nobody · not used yet".
- Under the grid when the grouping has people with no value: "<n> people with no <field
  label> — the whole-company person covers them."
- The banner counts gaps for the grouping shown AND says so when other groupings have gaps
  ("2 more in Country of work" — clicking switches).
- The picker for a unit lists people who work in that unit first.
- Remember the chosen grouping per user for the session (state only; no new stored field).

## 4. Safety rails

- Flag off ⇒ payload and screen identical to today (test it: deep-compare `get_people()`
  before/after your change on the same fixture with the flag off).
- Re-keying in `merge_units` runs in one transaction with the refusal check first.
- Never delete responsibility rows as a side effect of a grouping edit.

## 5. Numbered test cases

1. Flag off: `get_people()` deep-equals the base-commit payload on the `MatrixCase` fixture.
2. Flag on, no `grouping_id`: built-in columns == today's columns.
3. Flag on, field grouping: columns = company + its units, in unit order, with headcounts.
4. Hold a role on `unit:<id>` via `set_responsibility`; cell `held`; `scope_label` = unit name;
   `clear_responsibility` empties it.
5. Unit cell states: inherited (whole-company holder, incl. a no-fallback role), empty
   (nothing uses it), gap (simulate a step `{'mode':'role','role':…,'scope':'grouping',
   'grouping': <id>}` in a draft version and no whole-company holder).
6. Built-in grid, flag on: an unused no-fallback role no longer raises divisional gaps; a
   used one still does.
7. `set_responsibility` refuses an archived unit, a unit of a draft grouping, a bad key.
8. `archive_grouping` refuses while holders exist; succeeds after clearing.
9. `merge_units` re-keys holders; refuses on a same-role clash and changes nothing.
10. `rename_unit` refreshes `scope_label`.
11. Static contract + translation entries for every new string (pot, vi, id).
12. (Chrome, flag on) switch groupings; name somebody on a unit; give a covered unit its
    own; remove; banner text; Left/Right scroller still works with many units; 1500/390 px;
    console clean.
13. (Chrome, flag off) screen unchanged.

## 6. Deploy / verify

Modules: `pb_approval_config`, `pb_group` (version bumps). Tier `normal`. After release:
versions on five DBs, flag off, People & backups unchanged on a live sign-in page check
(read-only). Ledger §5 rule 8 applies.

## 7. Report back

As P1 §10, plus: the exact payload keys added to `get_people`, and anything P3 (engine +
step picker) must know.

## 8. Addendum after P1 (binding; overrides anything above that conflicts)

- Flag helper: `from odoo.addons.pb_group.models.pb_grouping import groupings_on` →
  `groupings_on(env)`. GQ6: `ir.config_parameter` is cached per process.
- `_grouping_in_use` is an `@api.model` method on `pb.grouping` taking the grouping;
  `archive_grouping` already refuses on a non-empty result — you only fill the method.
- Merged-away units are ARCHIVED, never deleted. `unit_label` still names them but
  `scope_key_for` never returns them. After your re-keying no active responsibility row may
  sit on an archived unit; the grid and gap check ignore archived-unit keys.
- Units carry a `named_by_hand` flag (auto-name tracking); `split_unit` restores auto names.
- `scope_key_for` may WRITE (creates value + unit for an unseen value, under sudo). Never
  call it from a read-only payload loop over all employees; use `scope_options()` /
  `_headcounts()` for the grid.
- `_employee_domain` applies the "who sees what" department limit of the reader.
- The grouping set-up is its own client action `pb_group.action_pb_grouping_studio` — the
  "New grouping" pill opens that action (Back returns to the opener).
- GQ9: for the 390 px check use a throw-away headless Chrome.
