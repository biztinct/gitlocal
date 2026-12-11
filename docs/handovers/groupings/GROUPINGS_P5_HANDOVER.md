# GROUPINGS P5 — "Another field": split people by any suitable employee field

Owner request, 11 December 2026 (after go-live): "what if I want to do a grouping based on
another field of the employee record? Something like a custom grouping." Owner chose: add a
sixth tile "Another field" that opens a searchable list; the five common fields stay up front.

Read `GROUPINGS_LEDGER.md` (rules §5, all GQ entries), `GROUPINGS_P1_REPORT.md` (the studio)
and `GROUPINGS_CLOSEOUT.md`. The feature is LIVE and switched on in all five databases.

## 1. Scope

Step 1 of Settings › Group › Add a grouping ("What splits your people?") gains a last tile
**"Another field"** ("Any other field on the employee record"). Choosing it shows a search
box and a list of the other usable employee fields; picking one behaves exactly like picking
one of the five tiles (same save, same steps 2 and 3, same Try a person).

### Binding non-goals

- No two-field groupings, no formula/condition groupings, no fields from related records
  (only fields readable directly on `hr.employee`).
- No change to units, holders, routes, the engine, People & backups or Workflow Studio —
  they already work for any `field_name` a grouping carries. Prove with the existing suites.
- The five up-front tiles, their labels, hints and order do not change.

## 2. Verified plumbing (do not re-derive)

- `pb_group/models/pb_grouping.py`: `ALLOWED_TYPES = ('many2one','selection','char')` (:62),
  `CUSTOM_PREFIX = 'x_pbfs_'` (:69), `usable_field(field)` (:72-79; stored or delegated),
  `_field_catalogue()` (:228-275; five fixed + Form-builder fields; `department_id`
  deliberately excluded — it is the built-in grouping), `_catalogue_entry(field_name)`
  (:278) is the gate every grouping's field passes through (`_field_label`, `start_grouping`
  validation), `_value_key` (:331), `_value_counts_for(field)`.
- `pb_group/models/pb_group_room_groupings.py`: `_grouping_fields(live)` (:121-134) builds
  the tiles `{field,label,hint,icon,custom,values,blank,taken}` and COUNTS every field — do
  not run that count over dozens of extra fields on every screen open.
- Studio UI: `pb_group/static/src/js/grouping_studio.js` (`get fields()` :103, `allTaken`
  :127), `static/src/xml/grouping_studio.xml`, shared shell `pb_guided_studio`.
- GQ4 (delegated fields), GQ5 (bare strings beside `_()`), GQ19 (a grouping's default name is
  shown in the reader's language while it still equals the field's default label — keep that
  working for the new fields).
- Translations: `pb_group/i18n` has a `.pot` and `vi_VN.po`; three comment markers per entry.

## 3. Design

- New `pb.grouping._other_fields()` → `[{field, label, type_hint}]`, sorted by label:
  every `hr.employee` field that passes `usable_field`, is not in `_field_catalogue()`, is
  not `department_id`, and is not on a deny list. Deny (keep it as one constant with a
  comment per family): technical/bookkeeping (`create_uid`, `write_uid`, `message_*`,
  `activity_*`, `parent_path`, `resource_*`, `tz`, `lang`, image/attachment refs, `user_id`,
  `work_contact_id`, sequence/colour, anything named `*_uid`), personal identifiers and
  private data (`name`, `legal_name`, any email/phone/mobile, `barcode`, `pin`,
  identification/passport/visa/permit/SSN/tax numbers, bank accounts, private address
  fields, emergency contacts, birthday/place of birth, `km_home_work`, passwords/tokens),
  and any field whose `groups` the current user is not in. When unsure, deny — a missing
  field is a small annoyance, a leaked private one is not. List in the report every field
  offered on `rize` and on `payobook` so the owner can see it.
- Labels come from the field's translated string (`fields_get` in the reader's language).
  Scan them: no label may contain "Odoo" (skip the field if it does). `type_hint` is one of
  three plain phrases: "A choice list", "A link to another record", "Short text".
- `_catalogue_entry(field_name)` also resolves a field from `_other_fields()` (hint "Another
  employee field", icon `tag`, `custom: False`) so validation, labels and existing groupings
  keep working. A grouping whose field later lands on the deny list or disappears follows
  the existing "field is missing" path — never a crash.
- `get_room` gains `grouping_other_fields` (no counts). New facade RPC
  `grouping_field_peek(field_name)` → `{values, blank, people, sample: [first 6 labels]}`,
  write-gated like the other studio RPCs and refusing any field not in the two catalogues.
- Screen: the "Another field" tile is last. Selected → below the tiles: search box + list
  (label + type hint; "Already a grouping" for taken ones). Picking one shows the same chips
  the tiles show ("12 values", "40 people blank" / "Everyone has one"), from the peek.
  Guidance, shown only when true, one short line each:
  - more than 50 values: "This would make <n> units. That is a lot to name people for."
  - a short-text field where almost every person has a different value: "Nearly everyone
    has a different value, so this would not group people." (still allowed).
  Empty search result: "No field matches. You can add your own in Form builder."
- One decision per step; no new step. 390 px: the list is a single column.

## 4. Safety rails

- Server-side: `start_grouping` (and any RPC taking a field name) refuses a field outside
  the two catalogues, whatever the client sends.
- The Form-builder fields keep their place among the tiles ("A field you added yourself").
- "Odoo" never appears in a user-visible string. Screen words: grouping, unit.

## 5. Numbered test cases

1. `_other_fields()` excludes the five tiles, `department_id`, every deny-list family (assert
   named examples from each family), and non-usable types; includes at least one known
   selection and one many2one field.
2. A field restricted to a group the user lacks is not offered.
3. `grouping_field_peek`: counts right on a fixture; refuses a denied/unknown field; refuses
   a reader without the write right.
4. `start_grouping` with an "other" field → draft; units fill; publish; `scope_key_for`
   returns the right unit; Try a person works.
5. `start_grouping` with a denied field → plain-words refusal.
6. Label in Vietnamese for a reader in Vietnamese; GQ19 default-name behaviour holds.
7. `get_room` without opening the list does no per-field counting for the other fields
   (assert via a query-count ceiling or by patching the counter).
8. Existing suites `pb_group`, `pb_approval_config`, `pb_lifecycle`: same failures as the
   base commit (GQ3), same messages.
9. Translations present (pot + vi) for every new string.
10. (Chrome, local + server clone) Add a grouping → Another field → search → pick → chips →
    Save and continue → units → publish → it appears in "Split by" on People & backups and
    in the step picker. 1500 px + 390 px (GQ9), EN + VI, console clean. Drop the clone.

## 6. Deploy / verify

Module `pb_group` (version bump). Tier `normal`. Release only inside the Sydney window
(Mon–Fri 1:00 am–12:59 pm, weekends all day), taking every ready PENDING row; outside it do
NOT release — mark the row ready and report. After release: version ×5, flag still '1',
no grouping created by the release, blocked-request counts unchanged.

## 7. Report back

`GROUPINGS_P5_REPORT.md`: as earlier reports, plus the full list of fields offered on rize
and payobook, the deny list, deviations, and new GQ entries (GQ28+). Update the close-out.
