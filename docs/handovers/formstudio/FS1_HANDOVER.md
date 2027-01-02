# FS-1 — Form builder engine (`pb_form_studio`), no host screen yet

Read first: `FORMSTUDIO_LEDGER.md` (same folder, MAIN checkout — rules are binding),
`docs/design/formstudio/FORM_STUDIO_DESIGN.md` (MAIN checkout) §1.2, §1.5, §2.1–§2.4,
§2.6 — that IS the architecture; build §2.2 as written unless a fact below or your own
verification contradicts it (then say so in the report, don't silently diverge), and
`docs/design/formstudio/FORM_STUDIO_POC.html` (open it in a browser — it is the look
and the interaction to build). The design's file:line facts are from 2026-11-01:
re-verify each one you rely on at `origin/19.1` and record the current file:line.

## Scope
1. New module `pb_form_studio` (engine; depends only on what it truly needs — never on
   a screen module: not `pb_people`, `pb_contracts`, `pb_employee_vault`).
   Models `pb.form.layout`, `pb.form.layout.draft`, `pb.form.field.meta`, facade
   `pb.form.studio` exactly per design §2.2: `get_studio`, `create_field`,
   `update_field` (never the type), `delete_field` with `field_references` blockers,
   `save_draft`, `publish` (version bump, audit entry, bus notify), plus
   `render(model, record)` → sections with values for a host to draw, and
   `write_values(model, record, vals)` → the ONLY write path for custom fields from a
   host (whitelist: custom fields of that model the user may write; coercion per type;
   record rules respected — never `sudo()` the record).
2. Field types v1: text, long text, whole number, decimal, money, yes/no, date,
   choice list (selection), link to a record (many2one, comodel from a short allowed
   list: employee, department, job, company, partner, country — a constant other
   modules can extend), file. Field names `x_pbfs_<slug>` (unique per model; slug from
   the label, ASCII, collisions numbered). Label + help per language (en, vi, id) so
   `fields_get` in the user's language returns them.
3. Visibility (`all | hr | admin`) materialised to the field's `groups` per design
   §2.3; changing it re-materialises. Required = Studio-level (checked in
   `write_values`), NOT a database NOT NULL.
4. Host contract (design §2.4) as a small registry: a host declares
   `{model, host_key, sections:[{id,title,kind:'open'|'locked'}]}` via a hook method
   other modules extend (`_pbfs_hosts()`); locked field names via
   `_pbfs_locked_fields(model)`. Ship ONE test host only: a dev-only client action
   (debug/admin, not on any menu a customer sees) on `res.partner` or a small test
   model, so the overlay can be exercised end to end.
5. Client: `PbFieldGrid` (generalised from `pb_contracts` `CdEditor` — CLONE the
   pattern into `pb_form_studio`, do not make `pb_contracts` depend on it yet; read
   and editable modes), `FormStudioOverlay` + `useFormStudio(model, hostKey)` (wand
   button, palette "New field" / "Add existing", drag between sections, properties
   panel, draft / publish sheet with a plain summary of what changes, delete with
   typed confirmation and the blockers list), per the POC.
6. Settings hub card "Form builder" → `FieldLibrary` client action: every custom field
   per record type (label, type, who sees it, where it is placed, used by), with
   edit / delete. Gate: `base.group_system` (R2) server-side on every facade method
   and on the card (`resolve_gates` precedent, design §1.5).

## Safety rails (binding; each has a test)
- Admin only (R2) — a payroll manager / HR manager / portal user is refused on every
  facade method (RPC) and never sees the wand or the card.
- `create_field` / `delete_field` are refused while any pay run is being worked out
  (find the real in-progress signal in `pb_payruns` / the run driver; record it), and
  refused for models outside the registered hosts. Never allow a field on payslip,
  payslip line, accounting, user, group, access or any `ir.*` / `res.users` model.
- Creating/deleting a field must leave every worker with the new registry (Odoo's
  registry signalling) — prove with a multi-worker local run: create in one request,
  read in another, no restart. No module upgrade may drop a custom field or its data:
  prove `-u pb_form_studio` and `-u` of the host's module keep fields and values.
- A custom field can never shadow, rename or re-type a standard field; standard
  fields can be placed/ordered (meta row) but never deleted or re-typed.
- Delete: typed confirmation client-side AND server re-check of blockers; values are
  exported to an attachment on the audit entry before the column is dropped.
- Layout fallback: unknown section → field moves to the "custom" section, never lost.
- Caps: 60 custom fields per record type, 30 per section, label ≤ 60 chars (plain
  refusals in screen words).
- Silent install: no field, layout, job, mail or approval row is created by install.

## Non-goals (binding)
No real host screen (employee, contract, lists, pay run) — later phases; no computed /
formula / related fields; no changing a field's type; no native-view (arch) editing;
no Explorer / Mapping / formula-catalogue wiring; no /my; no edits to the modules the
ledger forbids.

## Tests (numbered; all must pass + touched suites = baseline)
1 create each type → real stored column, right label in en/vi/id; 2 update label /
help / options / visibility (groups re-materialised; a non-HR user's `read` no longer
returns an `hr` field); 3 type change refused; 4 delete with a blocker refused and
listed; delete clean → column gone, values attachment on the audit entry; 5 draft per
user, publish bumps version, second admin's stale draft is told plainly; 6 layout
fallback; 7 `write_values` whitelist + coercion + required + record rules (a user who
cannot write the record is refused); 8 refusal while a pay run is being worked out;
9 forbidden models refused; 10 access matrix on every facade method + the card + the
dev host; 11 multi-worker registry proof; 12 upgrade keeps fields and data;
13 silent install; 14 caps; 15 PO gate vi/id + grep: no "Odoo" in any user-visible
string; 16 browser walk of the dev host and the Field library, desktop + phone,
console clean, screenshots compared with the POC.

## Report — `docs/handovers/formstudio/FS1_REPORT.md` on branch `fs-1`
As the ledger says, plus: THE HOST CONTRACT written out for the next builders (how a
screen module registers a host, calls `render` / `write_values`, mounts
`useFormStudio` and `PbFieldGrid`) with a minimal worked example, and the exact list
of what the dev host does that a real host must repeat.
