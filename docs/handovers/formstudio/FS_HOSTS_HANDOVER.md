# FS-2 … FS-6 — Form builder on real screens (five builders side by side)

Read first (MAIN checkout unless said): `FORMSTUDIO_LEDGER.md` (rules + rulings R1–R9,
binding); `FS_HOST_FACTS.md` (verified seams at origin/19.1 — do not re-derive; cite
its section when you use a seam, re-check the line numbers you touch);
`FS1_REPORT.md` on `origin/fs-1` — "THE HOST CONTRACT" is binding (register a host,
`render`, `write_values`, `useFormStudio`, `PbFieldGrid`, the list/export field
helper, the copy-names helper, the native-view sync helper);
`docs/design/formstudio/FORM_STUDIO_DESIGN.md` §2.3–§2.6 and the POC html (the look).

**All five branch from `origin/fs-1`** (`fs-2` … `fs-6`); own database `fs_<n>_t`, own
port; five builders share this Mac — run tests with `--test-tags` scoped to your
modules, one odoo process at a time, and drop your database when done.
**Each builder works in its OWN new bridge module** (named below) so the five
branches merge without conflict. Nobody edits `pb_form_studio` itself: if the engine
lacks something, extend it by `_inherit` in your bridge and write the wanted engine
change as a merge-time task with the exact diff. Shared files nobody touches:
`pb_theme` (FS-6 only), `pb_filter_kit` (FS-4 only), `biz_access` (FS-5 only).
Every bridge: silent install (creates no field, layout, view content, job, mail);
admin-only Studio actions (R2); the word "Odoo" never user-visible; vi/id PO; phone
width; design mandate.

## FS-2 — Employee record · module `pb_form_studio_people` (depends `pb_form_studio`, `pb_people`, `pb_employee_vault`)
1. Register host `hr.employee` (fields are created on `hr.employee` ONLY — never
   `hr.version`, `hr.employee.public`; FACTS §F). Locked standard sections = the side
   panel's existing tabs/groups.
2. Side panel (FACTS §A.2/A.3): new tab **"Company details"** by the `pb_job_change`
   pattern (`patch(Employee360Drawer.prototype)` + `t-inherit` extension): sections
   from the published layout drawn with `PbFieldGrid`, EDITABLE for HR with one Save
   (R8) → `pb.form.studio.write_values`; look-only for readers who cannot write the
   employee; empty state when no custom field exists (tab hidden for non-admins,
   an "Add your own fields" prompt for the administrator). Wand button in the panel
   header (administrator only) opens the Form builder overlay over this tab. Money
   masking and HR-only gate exactly as the panel does today.
3. Employee full page (`pb_employee_detail`): the same sections, look-only, by
   `get_employee_detail` `_inherit` + `t-inherit` — NB that payload is also the
   panel's `profile` (FACTS §A.2): add under a new key, do not disturb existing ones.
4. "Full details" (native `hr.view_employee_form`): a page "Company details" kept in
   step with the published layout through the engine's native-view sync helper
   (a Studio-owned inherited view; regenerated on publish; never hand-edited).
5. People list filters: custom fields of filterable types (choice, yes/no, link,
   date) offered as filters via `_pbf_spec` `_inherit`; a saved view that uses one is
   a delete blocker (register it with the engine's `field_references`).
Tests: 1 admin adds a field with the wand → appears in the tab, full page, Full
details, in en/vi/id; 2 HR edits + saves in the panel, value identical in all three
places; required + type refusal in plain words; 3 visibility `hr` / `admin` hidden
from others in all three places (RPC too); 4 a user who cannot write the employee
sees look-only; a line manager / employee / portal user reaches nothing; 5 layout
re-order after publish shows without reload of the server (bus) and after reload;
6 delete a field → gone everywhere, no broken view, Full details still opens;
7 `-u` of `pb_people`, `pb_employee_vault`, this module keeps fields, values, layout
and the native page; 8 filter by a custom field; saved view blocks delete; 9 the two
static-contract tests that read the vault's source (FACTS §A.4) still pass;
10 silent install; 11 PO gate + grep; 12 browser walk desktop + phone, console clean.

## FS-3 — Contract · module `pb_form_studio_contracts` (depends `pb_form_studio`, `pb_contracts`, `pb_people_advanced`)
1. Register host `hr.contract` (our ported model — never `hr.version`,
   `hr.contract.history`). Custom contract fields are created `copied=True` (R7).
2. Contract side panel (FACTS §B.2): `_inherit='pb.contracts'`, `_cd_terms` → append
   group "Company details" built from the published layout; because the write
   whitelist is derived from `_cd_terms`, saving follows — keep it going through
   `_cd_propose` so R9 holds (same approval as other terms; test both with and
   without a published route). Add the missing kinds by overriding
   `_cd_field_entry` / `_cd_coerce_term` and patching the Terms tab / `CdEditor`
   from outside: yes/no (real Boolean — the existing `toggle` assumes a selection),
   long text, file, link to a record (`lookup_contract_m2o` override honouring the
   engine's allowed comodels; never mutate `_M2O_WHITELIST`). Wand button in the
   panel header (administrator only).
3. Contract full page (`pb_contract_detail`): same sections look-only. Native
   `hr.contract` form: "Company details" page via the native-view sync helper.
4. Renewal (R7): `_inherit` the renewal wizard (`create_contract`, FACTS §B.3) so
   every custom contract field value is carried to the new contract on BOTH paths
   (wizard and "Make it permanent"); the import-driven `contract.copy()` already
   carries them — prove both agree. Trial/probation rules of the renewal unchanged.
5. Contracts board filters via `_pbf_spec` `_inherit` (as FS-2 item 5).
Tests: 1 each field type add → edit in the panel → value on full page + native form;
2 approval: route published → change waits, approver sees the label + old → new,
approve writes / refuse leaves; no route → saves at once; 3 renewal by wizard and by
import both carry values; standard carried items unchanged (golden of the wizard's
vals for a contract with no custom field); 4 visibility + access matrix (contract
manager, HR without contract rights, payroll, line manager, employee, portal; screen
+ RPC); 5 FILLIN review, scope tabs, components and history tabs unaffected (touched
suites = baseline); 6 one payslip recomputed identical before/after a custom field
is added, edited, deleted; 7 delete → gone everywhere; 8 `-u` keeps everything;
9 silent install; 10 PO gate + grep; 11 browser walk desktop + phone, console clean.

## FS-4 — Lists and columns · module `pb_form_studio_lists` (+ the column model in `pb_filter_kit`, which only this builder edits)
1. `pb_filter_kit`: `columns` (Json) on `pb.filter.view` (per-user / shared saved
   view) + `pb.list.layout` (screen key, company, columns = the company default,
   administrator only); API beside `pbf_save` / `pbf_update`; effective columns =
   company default → the user's own choice. Version raise + migration-safe (new
   nullable column only).
2. A reusable `PbListTable` + `ColumnsButton` (choose, reorder by drag, reset;
   "Just me" for everyone, "For everyone" for the administrator) in the kit's
   assets, honouring the existing filter layout, sort and paging of the board.
3. People list: add a **table view** beside the cards (toggle remembered per user;
   cards stay the default; same rows, same click → side panel, same bulk tick) by
   `patch(PbPeople.prototype)` + `t-inherit` (precedent `pb_agency_staff`, FACTS
   §A.2) and a server `_inherit` that returns the extra column values for the page
   (standard column set = what the card shows today + custom fields marked "Show in
   lists"; values respect field visibility and money masking). Contracts board: the
   same.
4. Records Desk: keep its chooser, move its column choice from the browser to the
   saved-view store so it follows the user across devices (one-time read of the old
   browser value so nobody loses their set-up) — via `patch` from this module.
5. Excel download of the table view = the visible columns in order (formula-injection
   safe; no "Odoo" in file or sheet names).
Tests: 1 table shows the same people/contracts and counts as the cards under every
filter; 2 choose/reorder/reset, per user; company default by administrator only;
3 custom field column appears when marked "Show in lists", disappears when
unmarked/deleted (a saved column set naming a deleted field never breaks the list);
4 visibility + masking in table and Excel; 5 paging/sort/bulk tick/side-panel open
unchanged; 6 Records Desk choice survives a new browser; 7 performance: People table
with 500 rows and 10 custom columns — one extra query per page, record timings;
8 kit's ~30 other boards unaffected (kit suite = baseline); 9 silent install; 10 PO
gate + grep; 11 browser walk desktop + phone (table scrolls sideways inside its own
box, never the page), console clean.

## FS-5 — Reach everywhere · module `pb_form_studio_reach` (+ one hook in `biz_access`, which only this builder edits)
Per `FS_HOST_FACTS.md` §D, for custom fields on employee and contract:
1. Pay formulas: fields marked "Use in pay formulas" (number, money, yes/no, choice,
   date) offered as inputs under their own prefix by cloning
   `pb_me_tax/models/formula_sources.py` (`_inherit='hr.formula.config'`, both the
   catalogue and the values; `checked_read`). A field used by any formula or mapping
   is a delete blocker (register with `field_references`) — incl. the pay-data
   import mappings that would otherwise be deleted silently.
2. Records (Master records) and therefore the Updates sheets: `_inherit
   'pb.records.desk'` `_master_fields` append (writable where the user may write).
3. Mapping: already dynamic — add a named lane "Company details" if a clean seam
   exists; else leave and say so.
4. My Payobook › My details: fields with visibility "Everyone", SEE ONLY (R3), by
   subclassing the details controller + template inherit; the employee record there
   is read with elevated rights, so pick `Everyone` fields explicitly — an `hr` or
   `admin` field must never reach the page (test with a forged request too).
5. Reports: Explorer — one "Company details" dimension per custom employee field of
   type choice / yes-no / link (current value, labelled "as of today"); if the facts
   table design makes that unsafe or slow, do NOT force it: report and leave.
6. Access: a small hook in `biz_access` so custom fields are listed in the Access
   catalogue under their record type (unknown-field default stays as today).
7. Timeline: an audit rule so changes to custom fields show on the employee and
   contract timeline (label, old → new; file fields: name only).
8. Learn: one short lesson "Add your own fields" in the existing lesson format, and
   update any lesson/tour that walks the employee or contract side panel if the new
   tab changes its steps (standing rule: lessons follow screen changes).
Tests: one numbered case per item above incl. the negative (unmarked field not
offered; hidden field not leaked on /my, in Updates sheets, in Explorer export); a
payslip using a custom field as a formula input computes with the value and is
identical when the field is unused; delete blockers list formula, mapping, import
mapping, saved view; silent install; PO gate + grep; browser walk.

## FS-6 — Restyle the employee and contract "advanced form" pages (R6) · edits `pb_theme` (only this builder) + a new `pb_form_native_look` if code is needed
Today both native forms opt out of the current look (`vu-form-native`,
`pb_theme/views/vu_native_forms.xml:9-31`; engine in `biz_theme`, design §1.1).
Goal: both pages in the current Payobook look (carded sections, header, tabs) with
NOTHING lost: every field, button, smart button, tab and inherited page that shows
today still shows, saves, and obeys the same visibility — including pages other
modules inject (Vietnam payroll, Tax details, bank notes, work segments, "another
person's name" notice…) and the "Company details" page FS-2/FS-3 will add.
Method: record a baseline first — for each of several roles (administrator, HR
manager, payroll manager, HR user) and each country company, dump the rendered
field/button/page list of both forms (name, label, visible, readonly) BEFORE; make
the change; dump AFTER; the diff must be empty except styling. Find why the opt-out
was added (git log/blame of that file + ledger notes) and fix that cause rather than
just deleting the opt-out; if a specific widget cannot work in the carded engine,
keep that one block stock inside the new page and say so. No change to what any
field means or who may edit it; no field moved between tabs; save/discard, chatter,
attachments, status bar and smart buttons all work; dialogs and sub-lists stay stock
(the engine is off there by design).
Tests: 1 baseline-vs-after dumps identical (all roles × forms × companies);
2 create, edit, save, discard on both forms; 3 every notebook page opens without a
console error; 4 phone width usable; 5 screenshots before/after of both forms in the
report; 6 other native forms unchanged (spot-check five); 7 touched suites =
baseline; 8 grep: no "Odoo" newly visible. If the full restyle cannot be made safe,
ship the largest safe part and list exactly what stays stock and why.

---

## ADDENDUM 2026-11-19 (after the FS-1 report, the field audit, and rulings R10–R13) — binding, overrides anything above that disagrees

1. **Visibility is enforced by the ENGINE, not by the ORM.** FS-1 found that a field's
   `groups` does nothing for manual fields on this build (FS1_REPORT.md, the finding
   + the seven gotchas — read them). Wherever this handover says "the ORM hides it" /
   "via the field's groups", use the engine's paths instead (`render`, `write_values`,
   `fields_for`, the native-view sync) and NEVER read a custom field's value with a
   plain `read` / `search_read` / `fields_get` loop in a host payload, list page,
   export, sheet, formula catalogue, report or portal page. Every host test matrix
   must include: a user who should not see a field gets neither the label nor the
   value through your screen, your RPC methods, your export.
2. **Country of Work (R10).** Each host declares its `country_field` in its host
   registration, as the FS-1 host contract describes. For `hr.employee` it is the
   field behind the "Payroll Country" / "Country of Work" box — exact field name and
   semantics in `FIELD_AUDIT_FACTS.md` §6 (MAIN checkout); for `hr.contract` it is
   reached through the contract's employee. A country-limited field is absent for
   records of other countries on every surface you build (panel tab, full page,
   native page, list cell blank, sheets, My Payobook, formula input → empty value).
   Country limiting is about RELEVANCE, not secrecy (design decision: it is not an
   access boundary; "who can see it" is). Add one test per surface.
3. **Publish sheet wording:** FS-2 adds one plain line to the engine's publish sheet
   via the documented seam (or lists it as a merge task): "A field's type cannot be
   changed after it is published."
4. **R13 (standing):** anything a host makes possible from the backend must be
   doable on screen. No hidden switches: every flag you add is in the properties
   panel or the Form builder card.
5. **The employee native form is being cleaned up in parallel** by phase TIDY-E
   (branch `tidy-e`, new module `pb_employee_form_tidy`, `FIELD_TIDY_HANDOVER.md`):
   legacy country boxes hidden by Country of Work / removed from the screen, and the
   box relabelled "Country of Work". FS-2's native "Company details" page must not
   depend on any box TIDY-E removes, and must sit correctly whether or not TIDY-E is
   installed (anchor on the notebook, not on a legacy page).
6. **FS-6 (restyle) is NOT launched with this wave** — it starts after TIDY-E is
   merged, from a branch that has both. FS-2…FS-5 launch now.
7. The engine's gotchas could not be written to the ledger by its builder: treat the
   "pitfalls / gotchas" section of FS1_REPORT.md as part of the ledger.

---

## ADDENDUM 2 (2026-11-19 evening) — ruling R14: fields on My Payobook, chosen per field (replaces R3 and FS-5 item 4 "see only")

Contract between three builders (code against it exactly; names are binding):

**Engine — FS-1 builder, follow-up on branch `fs-1` (additive; hosts merge it later):**
- `pb.form.field.meta` gains `portal_show` (bool), `portal_edit` (bool), `portal_mode`
  (`approve` default | `instant`). A meta row may exist for a STANDARD field of a host
  (no field is created; the row only carries flags/placement).
- Host registration gains `portal: True|False` and `standard_fields`: the list of
  standard field names the host offers to the Studio (label taken from the field).
- Hooks other modules extend: `_pbfs_portal_locked(model)` → `{field: reason}` (may be
  shown, never employee-changeable) and `_pbfs_portal_hidden(model)` → `{field:
  reason}` (never shown). The engine refuses to save a forbidden tick (server-side),
  and the properties panel shows the tick greyed with the reason. Only types the
  engine can edit safely are changeable (text, long text, number, date, choice,
  yes/no, link from the allowed list); others can be shown only.
- `fields_for(model, 'portal')` → fields with `portal_show`, each `{name, label, help,
  type, options, section, edit: bool, mode}` in layout order, labels in the caller's
  language, Country of Work honoured via a `record` argument; safe to use around a
  record read with elevated rights. It no longer depends on "who can see it" being
  Everyone — `portal_show` is the switch (a field hidden from HR users can still be
  shown to its own employee if ticked; say so in the panel help).
- `portal_values(model, record)` → display values for those fields;
  `portal_check(model, record, vals)` → validates + coerces a proposed change, refuses
  anything not `edit` for that record, returns `{'instant': {...}, 'approve': {...}}`;
  `portal_apply(model, record, vals, origin)` → the single write path (history line:
  who proposed, who approved or "saved at once", label, old → new; no `sudo` leak of
  other fields).
- Properties panel + Field library show the two ticks and the mode. Tests for each.

**Employee host — FS-2:** registers `portal: True`; `standard_fields` = the standard
boxes an HR user sees on the employee screens that are still on screen after the
clean-up (take the KEEP rows of the audit's verdict table — the name-free copy
committed on branch `tidy-e`, or `FIELD_AUDIT_FACTS.md`); in Form builder mode these
standard fields are listed with their two ticks (they cannot be deleted, renamed or
re-typed). Implements the two hooks for `hr.employee` with R14's locked list:
hidden = wage / pay figures; locked = contract terms, anything in the formula input
catalogue, bank fields, tax numbers and status (owned by Tax details), Country of
Work, company, manager, department, job, user/login/access fields, and every field
the existing My details page already lets the employee change through its own flow
(mark those "Already on My details" — never offer the same field twice).

**My Payobook — FS-5 (replaces its item 4):** on My Payobook › My details a section
(or sections, following the published layout's section titles) built ONLY from
`fields_for('hr.employee', 'portal', record)` / `portal_values`. A field with `edit`
shows a change control; on submit call `portal_check`; the `instant` part →
`portal_apply` at once; the `approve` part → one change request through the existing
"employee proposes → HR approves" mechanism of `pb_me_details` (subclass / extend as
`pb_me_tax` does — never edit `pb_me_details` or `pb_me_portal`), shown to HR in
Approvals with label and old → new, and to the employee under My requests; on
approval → `portal_apply`; on refusal nothing changes and the employee sees the
reason. One open request per field (a second replaces the first, as Tax details
does). Tests: shown-only vs changeable; instant vs approve; locked/hidden field
forged in the POST → refused; another employee's record → refused; Country of Work
limit; unticking a field while a request is open → request closed with a plain note;
vi/id; phone width. FS-5 tests against a test-only host until FS-2's real host is
merged; list the merge check.
