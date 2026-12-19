# GROUPINGS P1 — report

Implemented by Opus, 11 December 2026. Spec: `GROUPINGS_P1_HANDOVER.md`. Ledger: `GROUPINGS_LEDGER.md`.

## 1. What was built

`pb_group` 19.0.2.1.5 → **19.0.2.2.0**, everything behind `ir.config_parameter`
`pb_group.groupings` (absent/off in every live database).

| File | What |
|---|---|
| `pb_group/models/pb_grouping.py` (new) | `pb.grouping`, `pb.grouping.unit`, `pb.grouping.value`; built-in grouping (`_ensure_builtin`); resolver API `scope_key_for`, `scope_options`, `unit_label`; `_field_catalogue`, `_employee_domain`, `_value_key`, `_value_counts_for`, `_headcounts`, `sync_units`, `unit_for`, `_make_value` (savepoint + unique index for races), `_grouping_in_use` hook (returns `[]`), `_cron_sync_units`; `usable_field()`, `groupings_on()`, `FLAG` |
| `pb_group/models/pb_group_room_groupings.py` (new) | `get_room()` gains `groupings_on`, `groupings`, `grouping_fields`, `grouping_draft`; RPCs `start_grouping`, `rename_grouping`, `rename_unit`, `merge_units`, `split_unit`, `publish_grouping`, `archive_grouping`, `discard_grouping_draft` (write gate), `try_grouping_person`, `grouping_people` (read gate); all refuse in plain words while the flag is off |
| `hooks.py`, `migrations/19.0.2.2.0/post-groupings.py` (new) | create the one built-in row ("Departments", live, sequence 1), idempotent |
| `data/ir_cron.xml` (new) | daily "Groupings: new values become units" (noupdate; no-op while the flag is off) |
| `security/ir.model.access.csv` | user read; group admin read/write/create; system full — for the 3 models |
| `views/pb_group_action.xml` | client action record `pb_group.action_pb_grouping_studio` (tag `pb_grouping_studio`) |
| `static/src/xml/group_room.xml`, `js/group_room.js`, `scss/group_room.scss` | Groupings card above Divisions (`t-if="groupingsOn"`), tiles, Main chip, unit chips (8 + "and N more"), amber No value chip, Edit units (built-in: scrolls to and outlines the Divisions card), "Unfinished — continue" + Discard, up to two suggestion rows, "This field was removed" + Put away |
| `static/src/{js,xml,scss}/grouping_studio.*` (new) | three-step studio on the shared `pb_guided_studio` shell (new dependency): field tiles, units list (tick, rename, merge, split, search above 60), check and name, side "so far" card and dark Try it card backed by `try_grouping_person` |
| `i18n/pb_group.pot`, `i18n/vi_VN.po` | full export (+142 msgids), every new string translated to Vietnamese with all three markers |
| `tests/test_groupings.py` (new), `tests/test_static_contract.py` | cases 1–12 + payload round trip; asset list and allowed `pbgs-` shell classes |

### Deviations from the handover (and why)

1. **Delegated fields count as usable.** `job_id`, `work_location_id`, `employee_type` are
   `store=False, inherited=True` on `hr.employee` (they live on `hr.version`); a plain `store`
   test dropped them. `usable_field()` accepts stored OR inherited fields (GQ4).
2. **Work site hint** is "Office, branch or factory" (mock-up: "Office, farm or factory") — tenant-neutral wording rule.
3. **Unit naming rule** uses a stored `named_by_hand` flag on the unit (set by `rename_unit`)
   instead of comparing names; `split_unit` also puts an auto-named kept unit back to its
   first value's label so a split really reverses a merge.
4. **Studio is its own client action** (opened with `doAction`, Back returns to the opener's
   breadcrumb — Group screen or the Group step in Settings) rather than a modal; Escape outside
   a text box closes it, and every change is already saved server-side, so the draft is kept.
5. **Edit mode** opens at step 2; step 1 is shown locked; "Put this grouping away" sits on
   step 3 (test 14 needs it). A draft gets "Discard this grouping" on step 3 and "Discard" on its card tile.
6. **Draft ownership** = `create_uid` (one draft per reader); "taken" means a live grouping only.
7. **`grouping_people` / `try_grouping_person`** return name + job title only (what the public
   employee card already shows), restricted to `_employee_domain()`.
8. **`_employee_domain()` also narrows by visible departments** for a reader held to some
   departments (same "who sees what" rule the room applies to division counts).
9. Built-in row name is stored in English and shown through `_("Departments")` until renamed.

## 2. Tests

| # | Case | Result |
|---|---|---|
| 1 | built-in once after install + two migration runs; cannot archive/delete/re-kind; rename works; division and link counts unchanged | pass |
| 2 | catalogue: present + allowed types only, no `department_id`, Form-builder choice and text fields in, long text out, icons exist | pass |
| 3 | `start_grouping('company_id')` counts = `search_count`; re-aim keeps one draft | pass |
| 4 | `_value_key` many2one / selection / char (accents + case) / empty; first spelling kept | pass |
| 5 | sync idempotent, new value → own unit, merge survives, nothing deleted | pass |
| 6 | merge / split, auto-name rule, cross-grouping merge refused | pass |
| 7 | `scope_key_for` unit / merged / no value / empty employee / built-in = `division_for` | pass |
| 8 | `unit_for` creates once, second call same unit; race path returns the existing row | pass |
| 9 | one live grouping per field (RPC sentence, model constraint/index), freed after put away; zero units refused | pass |
| 10 | flag off: empty payload, all 10 RPCs refuse, cron no-op, absent = off | pass |
| 11 | HR user: reads, cannot write (AccessError ×7), can try a person; no-access user gets nothing | pass |
| 12 | removed field: `field_missing`, nothing raises, can be put away | pass |
| 13 | static contract + Vietnamese catalogue tests | pass |

Suite totals (local, copy of a recent walk database): base commit **46 tests, 0 failed**;
P1 **59 tests, 0 failed, 0 errors**.

## 3. Chrome

- **14 (flag on, local, 1500 px):** Add a grouping → Country of work (3 values) → merged
  Indonesia + Singapore ("Indonesia + Singapore") → renamed → try a person ("… is in no unit —
  …covers them", then "Lim Jia Hui is in DEMO South-East Asia") → renamed grouping → Create →
  done card → Back to Group → reload: persisted → Edit units → Split (hand-named unit kept its
  name) → step 1 locked → Put this grouping away (confirm) → back on Group, tile gone. Console clean.
- **390 px (local + server clone, headless Chrome emulation, GQ9):** card, field tiles, units,
  check, side cards; no sideways scroll (a tile overflow found at 390 px was fixed: one column under 760 px).
- **15 (flag off):** Groupings card absent, sections exactly `group, rates, divisions, who` as
  before; division drawer and "Attach a department" picker open. Console clean. Same on the server clone.
- **16 (HR user, not group admin):** card visible read-only, no buttons (same as the Divisions
  card for that user); opening the studio says "Only an administrator can set up groupings."
- **Server clone (claude_clone from p0clone):** upgrade 0 errors, 19.0.2.2.0, one built-in row,
  switch absent; flag-off screen unchanged; flag on (clone only) full create flow in Vietnamese
  at 1500 and 390 px, console clean. Clone dropped; screenshots deleted; local DBs dropped.

## 4. Release

Released inside the Sydney window as ONE combined release (the only other ready row, the
Approval Matrix "Create a workflow" card fix, rode along per the combined-release rule):

- Run `pbrel-20261210-230734-24237`, tier normal, commit `04a4605cb`, 11 December 2026
  10:07–10:17 am Sydney, **RESULT OK**, 554 s down.
- `pb_group` **19.0.2.2.0** and `pb_approval_config` **19.0.1.11.2** on payobook,
  payobook_template, p0clone, rize, sudima; five upgrades, 0 errors each.
- Every database: exactly one built-in grouping row, no other; `pb_group.groupings` absent (off).
  Divisions / links after: payobook 8/9, rize 35/31, others 0/0 (no "before" snapshot was taken
  on the live databases; the upgrade code writes no division data and test 1 asserts it).
- Both module trees byte-identical with the commit; no ERROR/CRITICAL in the server log since the
  restart; payobook.com, rize and sudima sign-in pages answer 200. The live screens were not
  opened in a browser (switch is off; the clone check covered the off state).
- PENDING: both rows moved to Released.

## 5. Commits on 19.1

- `d77f8f91e` GROUPINGS P1: groupings, units and the Add a grouping studio (flag off)
- `04a4605cb` GROUPINGS P1: pending row (ready, combined release with the workflow card fix)
- this report + PENDING history (see git log)

## 6. New gotchas

GQ4–GQ9 in `GROUPINGS_LEDGER.md` §7 (delegated fields not stored; tuple strings in `.pot`;
cached config parameter; filestore-less local copies; Odoo `assertRaises` tuple; browser
tooling for phone width).

## 7. For P2 (approvals)

- Read units only through `pb.grouping` (`scope_key_for(employee)`, `scope_options()`,
  `unit_label(key)`); the built-in grouping is `kind='division'`, keys `division:<id>`.
- Fill `pb.grouping._grouping_in_use(grouping)` (an `@api.model` on `pb.grouping`, returns a
  list of names); `archive_grouping` already refuses with them.
- Merged-away units are archived, never deleted — a responsibility on one keeps resolving its
  `unit_label`, but `scope_key_for` will never return it again; P2's gap check must treat
  archived unit keys as "gone".
- `scope_key_for` on a field grouping may CREATE a value+unit for a never-seen value (sudo).
  Calling it inside an approval is safe but writes.
- Headcounts are scoped to `_employee_domain()` (group members, narrowed by who sees what);
  the built-in tile uses the room's own division figures.
- The flag check helper is `pb_group.models.pb_grouping.groupings_on(env)`.
