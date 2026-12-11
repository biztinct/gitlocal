# GROUPINGS — design, conventions and gotcha ledger

Programme started 11 December 2026. Owner-approved mock-up: `docs/design/groupings-poc.html`
(open it in a browser — five tabs; it is the visual and wording reference for every phase).
Every phase handover in this folder references this file. Add a `GQ<n>` entry whenever a new
gotcha is hit; never renumber.

## 1. What we are building (one paragraph)

Today approvals can only place a responsibility (HR lead, Finance approver…) on the whole
company or on a **division** = a hand-picked, dated set of departments (`pb.division`,
scope key `division:<id>`). Tenants whose real split is country of work, site, legal entity or
a field of their own cannot express that. We add **groupings**: a grouping splits the active
employees into **units** by ONE stored `hr.employee` field. Units fill themselves from the
values on employee records; values can be merged by hand into bigger units. A responsibility
can be held per unit (scope key `unit:<id>`), each route step says which grouping it looks at
("the HR lead for the person's country of work"), and Workflow Studio can filter on a
grouping. The existing divisions are NOT migrated: they are exposed as the built-in grouping.

## 2. Owner decisions (binding)

| # | Decision |
|---|---|
| D1 | Screen words: **grouping** (the way of splitting) and **unit** (each piece). Never "division" on new screens. Never "group" for this (it already means the companies the owner owns). |
| D2 | One field per grouping → every person is in at most one unit of a grouping. No rule builder, no overlapping groups. |
| D3 | Units fill themselves; a new value on an employee record becomes a new unit by itself. Merging values is by hand. |
| D4 | A unit with nobody named is covered by the whole-company person. Warn only where a route in use would really stop. A request nobody can decide STOPS and says so — never skipped, never auto-approved. |
| D5 | "Choose by country of work" folds into "the <responsibility> for the person's <grouping>". Existing country steps keep working untouched (engineering choice: no automatic conversion — the two have different fallbacks). |
| D6 | Groupings are offered in Workflow Studio "Only for matching records". |
| D7 | Not in v1: two-field splits, dated unit changes, groupings of things other than people, changing which grouping is "main". |

## 3. Architecture (binding across phases)

- **Home module: `pb_group`.** Models `pb.grouping`, `pb.grouping.unit`, `pb.grouping.value`.
- **Two kinds** (`pb.grouping.kind`):
  - `field` — split by one stored employee field (`field_name`). Units are `pb.grouping.unit`
    rows; scope key `unit:<unit id>`.
  - `division` — the ONE built-in grouping wrapping `pb.division`. Its units ARE the
    divisions; scope key stays `division:<id>` so every existing responsibility row, binding
    and reader (`division_for` has ~15 callers: explorer, scheme map, visibility, pay review…)
    keeps working with zero data migration. It is the "main" grouping, fixed in v1.
- **One public resolver API** on `pb.grouping` (consumers never read units directly):
  `scope_key_for(employee, on_date=None) -> str` (`''` when the person has no unit),
  `scope_options() -> [{'key','label','people'}]`, `unit_label(scope_key) -> str`.
- **Feature flag** `ir.config_parameter` `pb_group.groupings` (`'1'` = on, anything else =
  off; default off). While off, no screen shows anything new and runtime behaviour is
  byte-identical to before. The final phase turns it on in a migration. Reason: `pb_group`,
  `pb_approval_config` etc. are released by other operators' combined releases, so
  half-built phases WILL reach production; they must be dormant.
- **Engine seam (P3)**: the engine (`biz_approval_workflow`) must not import `pb_group`.
  Step-level grouping is resolved through a registry hook, cloned from `SCOPE_RESOLVERS`
  (`biz_approval_workflow/models/chain_shim.py:56,160-169`), using the request employee from
  `engine._country_route_employee` (`engine.py:387-407`) — the same seam the country rule
  uses, so it works for every consumer including the ~24 models that build their own
  `_approval_context`.

## 4. Phases

| Phase | Scope | Flag |
|---|---|---|
| P1 | Models, resolver API, facade, "Add a grouping" studio + Groupings card on Settings › Group | off |
| P2 | Approvals › People & backups: "Split by" switcher, holders per unit, gaps only where a route asks | off |
| P3 | Route step picker sentence, engine resolution per step, preview, country option retired for new steps | off |
| P4 | Workflow Studio filter, wording sweep on the old Divisions card, Learn lessons/anchors, vi/id, flag ON, closeout | on |

## 5. Standing rules every phase agent must follow

1. **Worktree**: work only in `/Users/adity/Documents/GitHub/gitlocal-groupings` (branch
   `groupings`). Never touch `/Users/adity/Documents/GitHub/gitlocal` (dirty, hundreds of
   commits behind). Rebase onto latest `origin/19.1` before pushing; `git push origin
   HEAD:19.1`; never force-push.
2. **Read first**: `AGENTS.md`, `CLAUDE.md`, `docs/deploy/PENDING.md` (fetch first), this
   ledger, your phase handover, `docs/design/GUIDED_STUDIO_STANDARD.md`.
3. **White-label**: the word "Odoo" never appears in a user-visible string (labels, help,
   errors, toasts, `string=`, selection labels, `.po` msgstr, manifest description).
   Technical identifiers, comments, commit messages and these docs keep the real name.
4. **Plain, concise screens** (owner standing rule): one decision per step; a tile = short
   title + one line (~8 words); no paragraphs on a working screen; show a live preview
   instead of describing it. Premium Payobook look: `ic()` Lucide icons from
   `pb_import_kit/static/src/js/import_icons.js`, `.pbim-*` kit, kit colour tokens only, no
   emoji, no gradients, no `fa-` icons.
5. **Guided studio standard**: a set-up with 3+ decisions uses the shared shell
   `pb_guided_studio` (`GuidedStudio`, `useGuidedStudio`, `GsChoiceTiles`, `GsExample`…).
   Use the shell, do not copy it; never restyle `pbgs-` classes. Precedents to clone:
   `pb_leave_setup`, `pb_workforce_setup`, `pb_new_hire`.
6. **Translations**: every new user-visible string goes into the module's `.pot` AND
   `vi_VN.po` (and `id_ID.po` where the module ships one), translated, each entry carrying
   all three of `#. module: <name>`, `#. odoo-javascript` or `#. odoo-python`, and
   `#: code:addons/<module>/<path>:0`. Missing `#. module:` crashes the upgrade; missing the
   others silently leaves English. A msgid missing from the `.pot` is dropped in silence.
7. **Tests**: local copy `~/odoo19` (`README.md`, `runtests.sh`, venv, `odoo-local.conf`).
   Its `addons_path` ends at the MAIN checkout, not this worktree — override the addons path
   so the worktree is used, on a throw-away DB copy. Then Chrome walk-through locally at
   ~1500 px and 390 px with a clean console. Because these phases touch styling/assets, also
   run the final check on your OWN separately named server clone service (own port + DB),
   per `AGENTS.md`. Never start/stop the shared service for tests. Delete screenshots; stop
   services; drop throw-away DBs.
8. **Release**: add a row to `docs/deploy/PENDING.md` as soon as the phase needs deploying;
   mark it ready only after clone checks. Release hours (Australia/Sydney): Mon–Fri
   1:00 am–12:59 pm, all Sat/Sun. One combined release per window: the first releaser takes
   every ready row. Outside hours do NOT release — leave the row ready and report.
   `tools/release.sh <tier> <modules>`; five databases (`payobook`, `payobook_template`,
   `p0clone`, `rize`, `sudima`); never `abm`. Read `/opt/deploy-notes.md` on the server
   first. Owner hold in force: the "Create a workflow card fix" row goes "with the next
   release" — it may ride along in a combined release, never on its own.
9. **Commits**: feature-scoped, full technical language, ending with
   `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. The repo is public: no
   secrets, no customer data, no `RIZE/`, no `outputs/`. Demo/test records never contain
   "RIZE"; prefix DEMO.
10. **Report** back to the orchestrator in the format at the end of your handover. Write the
    same report to `docs/handovers/groupings/GROUPINGS_P<n>_REPORT.md` and commit it.

## 6. Verified platform facts (do not re-derive)

- `hr.employee` `_inherits` `hr.version`; `department_id`, `job_id`, `work_location_id`,
  `employee_type` are stored on `hr.version` and delegated. Searching/grouping employees by
  them works: `pb_timeoff/models/timeoff_tabs.py:180` (`_read_group(base,
  ['department_id'], ['__count'])`) and `:126-128`.
- Country of work = `hr.employee.payroll_country`, stored Selection
  (`pb_hr_payroll_base/models/hr_payroll_structure_base.py:266`; labelled "Country of Work" in
  `pb_employee_form_tidy/models/hr_employee.py:28`; more choices in
  `pb_hr_payroll_formula/models/employee_work_timezone.py:97`). `pb_group` does NOT depend on
  those modules — test `'payroll_country' in env['hr.employee']._fields`.
  `pbfs_country_of_work_id` is computed, not stored, unsearchable — never use it.
- `employee_type` and `category_ids` carry `groups=hr.group_hr_user` — read under `sudo()`
  for counts, return counts/labels only.
- Form-builder employee fields: real stored columns, `state='manual'`, name `x_pbfs_<slug>`
  (`pb_form_studio/models/form_studio.py:1061-1131`). List them with
  `[('model','=','hr.employee'),('state','=','manual'),('name','=like','x_pbfs_%')]`.
  Selection values are stored as `opt_1…opt_N`; labels come from the field's selection.
- Generic "distinct values + headcount" precedent:
  `pb_filter_kit/models/filter_mixin.py:370-413` (`_pbf_list_values`).
- `pb.division` API: `division_for(department, on_date)` (`pb_group/models/pb_division.py:108`),
  `_heads_by_division` (`:188`), `fold(text)` accent/lower-case folding (`:44`).
- Group ledger gotchas that bind new `pb_group` code (`docs/handovers/GROUP_LEDGER.md`): GR6
  (`complete_name` not stored — never in `order=`), GR11 (companies with
  `active_test=False`), GR12/GR17 (inline refusal; read `error.data.message`), GR21 (no
  getter + method with one name), GR26 (template values live in `useState`), GR34 (stored
  compute with a default never runs), GR42 (no plural in `_()`), GR54 (`_()` dies if the
  method has a local named `user`), GR58/59 (selection labels via `_()`; no `(key, _())`
  tuples at import time).

## 7. Gotcha ledger

- **GQ1** (design, 11 Dec): the local main checkout is far behind `origin/19.1`; an early
  study of it wrongly concluded the country approver "exists only in the mock-up". Always
  study the worktree.
- **GQ2** (P0 card fix, 11 Dec): `pb_approval_config`'s `.pot` is stale and the Vietnamese
  test only checks msgids present in the `.pot`; none of the 10 Dec country strings are in
  any catalogue. A green translation test proves nothing for new strings — check by hand.
- **GQ3** (P0, 11 Dec): the full `pb_approval_config` suite has 4 failures + 1 error at the
  base commit (two hard-coded colours, two Vietnamese checks in other modules, the
  catalogue-gap check, an inbox error). Compare against the base commit before blaming your
  change.
- **GQ4** (P1, 11 Dec): **delegated employee fields are NOT `store=True` on `hr.employee`.**
  `job_id`, `work_location_id`, `employee_type` live on `hr.version` and reach the employee
  through `_inherits`, so on `hr.employee` their field objects say `store=False,
  inherited=True`. A `field.store` test silently drops them from any field catalogue. Use
  `pb_grouping.usable_field()` (allowed type AND (`store` or `inherited`)); searching and
  `_read_group` on them from `hr.employee` work (ledger §6).
- **GQ5** (P1, 11 Dec): **the string extractor collects bare strings that sit in a tuple
  beside a `_()` call.** A catalogue written as `[('job_id', _("Job position"), …)]` put
  `job_id`, `company_id`… into the `.pot` as terms. Write labels as dicts keyed by the
  technical name (same lesson as the room's `_visibility_kinds`, SF97).
- **GQ6** (P1, 11 Dec): **`ir.config_parameter` is cached per server process.** Flipping
  `pb_group.groupings` with SQL does nothing to a running server until it restarts (or the
  cache signalling sequences move). Flip it through the ORM (`set_param`) or restart the
  service when testing on a copy.
- **GQ7** (P1, 11 Dec): **a local copy made with `createdb -T` has no filestore.** The asset
  bundles of the source database point at files that are not there and the screen stays on
  "Opening your workspace". Delete `/web/assets/%` attachments on the copy (and copy the
  source's filestore folder) before a Chrome walk.
- **GQ8** (P1, 11 Dec): the Odoo test `assertRaises` does not take a tuple of exceptions
  (`issubclass() arg 1 must be a class`). Catch `Exception` and check the type after.
- **GQ9** (P1, 11 Dec): this machine's Chrome extension window cannot be resized (stays
  1920 wide) and the DevTools MCP profile is locked by another session. Phone-width checks
  were done with a throw-away headless Chrome driven over CDP from Node 24 (built-in
  `WebSocket`), emulating 390 px; the driver lived in the scratchpad, not the repo.
- **GQ10** (P2, 11 Dec): **a translated msgid that is missing from the module's `.pot`
  never reaches the screen**, even when `vi_VN.po`/`id_ID.po` carry it with all three
  markers. People & backups showed "assignments need an approver…" in English to a
  Vietnamese reader for that reason; adding the msgid to `pb_approval_config.pot` fixed it.
  When a string shows in English, check the `.pot` first.
- **GQ11** (P2, 11 Dec): local walk copies of the `tf2_p7_walk` family have `admin` (uid 2)
  ARCHIVED; sign in as `tf7.admin@example.invalid` (en) / `tf7.admin.vi@example.invalid`
  (vi) after giving them a throw-away password and `group_approval_admin` on the copy. The
  Home screen of those copies logs "pb_home_hub: could not read the period state" (a
  `pb.pay.hub.get_period_state` error) — unrelated, present before P2. People & backups
  column headers are upper-cased by CSS: compare `innerText` case-insensitively in walk
  scripts.
- **GQ12** (P2, 11 Dec): `search(..., limit=0)` means NO limit in the ORM. When a list is
  filled in two searches ("people of this unit first, then the rest"), skip the second one
  when the first already reached the cap instead of passing `limit=0`.
- **GQ13** (P2, 11 Dec): the approval admin is usually NOT a group administrator. The
  grouping set-up (`pb_group.action_pb_grouping_studio`) refuses them, so People & backups
  draws "New grouping" only when `pb.group.room._can_write()` (payload `can_add_grouping`).
- **GQ14** (P3, 11 Dec): **never put loose words around a select in a template.** The mock-up's
  "The [HR lead ▾] for [the person's … ▾]" would hand translators "The" and "for" on their own
  (the builder already warns about this in `publishedNote`). The picker shows
  "[HR lead ▾] [for the person's country of work ▾]": each choice carries its own "for", so a
  Vietnamese reader gets "theo quốc gia làm việc của người đó" in the right order.
- **GQ15** (P3, 11 Dec): **`definition.validate` messages are plain English** (the module is
  pure Python, no `_()`), so every route error — the old ones and P3's `no_grouping`,
  `unknown_grouping`, `groupings_off` — reaches a Vietnamese reader in English. A translated
  copy needs a facade-side map by error code (P4 wording sweep).
- **GQ16** (P3, 11 Dec): **`responsibility.resolve(company, role, ['unit:12'])` may return the
  WHOLE-COMPANY row** when the role has `fallback_to_company` (it appends `''`). Code that must
  know whether a unit has its OWN holder compares `row.scope_key` with the key it asked for
  (`engine._grouping_step_rows`), never "row found ⇒ unit holder".
- **GQ17** (P3, 11 Dec): **the Inbox "facts" table prints every frozen fact**
  (`inbox_facade._facts`); a dict value would show as Python text. P3 hides its own two keys
  (`approval_unit_keys`, `approval_unit_employee`). The older country facts
  (`approval_work_country`, `approval_country_employee`) still print as raw codes — untouched.
- **GQ18** (P3, 11 Dec): a version's `summary` / `route_labels` are stored computes that depend
  on the definition only. Renaming a grouping does NOT refresh the words of a route already
  saved or published ("… for the person's country of work" keeps the old name) until the next
  save. Runtime is unaffected (it reads ids, not words).
- **GQ19** (P3, 11 Dec): **a grouping's name is data, stored in the language of whoever made
  it.** The studio suggests the field's English label ("Country of work"), so a Vietnamese
  route sentence read "theo country of work". `_route_phrase` now speaks the reader's language
  while the name still equals the field's English label (same rule as the built-in
  "Departments"); a name somebody typed is kept as typed. P2's "Split by" pills still show the
  stored name — P4 wording sweep.
- **GQ20** (P3, 11 Dec): the route sentence shown at the top of the builder after a save is the
  SERVER's stored sentence (`version.summary`, English only — `definition.sentence` has no
  `_()`); the browser mirror is translated but is replaced on every save. Pre-existing for every
  route; a Vietnamese reader sees "After it is sent in, the Người giữ ngân sách for the
  person's …". P4 wording sweep.
- **GQ21** (P3, 11 Dec): zsh treats a shell variable named `path` as `$PATH`: a loop variable
  `path=…` wiped every command (`cat: command not found`). Never name a shell variable `path`.
- **GQ22** (P4, 11 Dec): **never round-trip a hand-kept `.po` through `polib.save()`.** It reflows
  every entry and moves the hand-written section banners, so a 20-line change becomes a whole-file
  diff. Read with polib (to find an entry), write with plain text edits: append a new block with
  the three markers, or insert the missing `#.`/`#:` lines above an existing `msgid`.
- **GQ23** (P4, 11 Dec): **lxml hands out a NEW string on every `.text` / `.tail` read**, so
  `text is el.text` is always False. A template scan that pairs a text with its owner by identity
  silently blames the parent element; pair them by position (`(el.text, el), (el.tail, parent)`).
- **GQ24** (P4, 11 Dec): **a `noupdate` data record is still CREATED on `-u` when its xml id does
  not exist yet.** An `ir.config_parameter` record for `pb_group.groupings` would therefore be
  inserted on every upgraded database and clash with (or override) a value somebody set by hand.
  The switch-on is a migration (`19.0.2.5.0/post-switch-on.py`) plus `post_init_hook` for new
  databases, both through `hooks.switch_on_groupings` (absent → '1'; any value kept).
- **GQ25** (P4, 11 Dec): **never `git stash` in the worktree while a local test run reads it.**
  The run loads data files and `.po` catalogues during the upgrade and reads templates in tests; a
  five-second stash mixed base and P4 files into one run. That run was thrown away and repeated.
- **GQ26** (P4, 11 Dec): in Workflow Studio a filter value of `''` means "a rule still being
  written": the plain summary and the "When …" sentence leave it out, and the select's
  placeholder "Choose…" also has the value `''`. "The person is in no unit" is therefore stored as
  the key `none` (`workflow_definition.NO_UNIT`), never `''`.
- **GQ27** (P4, 11 Dec): **`hr.applicant` has a stored `employee_id`** (the employee made when the
  candidate is hired), so a hiring workflow is offered the grouping filter; a candidate not yet
  hired is "in no unit". Every record type with an `employee_id` to `hr.employee`, `hr.employee`
  itself, and any type that says who it is about (`_workflow_subject`) is offered the filter.
- **GQ28** (P5, 11 Dec): **a custom field's `groups` is not implemented by the platform**
  (`ir.model.fields.groups` is marked "unimplemented (empty table)"; `_instanciate_attrs` never reads
  it). A test that needs a field the reader may not read sets the FIELD OBJECT's `groups` attribute
  with `patch.object(field, 'groups', 'base.group_system')` for the duration of the test.
- **GQ29** (P5, 11 Dec): **`_has_field_access` answers True under sudo, and the Group room's RPCs
  switch to sudo** (`self.env['pb.grouping'].sudo()`), as does every `TransactionCase` env (uid 1 is
  forced to `su=True`). A rule that depends on WHO is asking must be resolved on the reader's model
  (`self.env['pb.grouping']`, not the sudo one) and checked with `self.env(su=False)`.
- **GQ30** (P5, 11 Dec): **a running local server keeps serving the JS bundle it built before a file
  was edited** (the `/web/assets/…` attachment kept its old checksum). After a JS/XML edit, stop the
  server, `DELETE FROM ir_attachment WHERE url LIKE '/web/assets/%'` on the walk copy and restart —
  otherwise the walk silently tests the old code.
- **GQ31** (P5, 11 Dec): **the "Another field" deny list matches WHOLE WORDS of the technical name
  and the English label**, so it also catches harmless fields whose words collide ("Absence policy
  family" was hidden by `family` until that word was dropped; a test field named `secret` vanished).
  When a tenant asks "why is my field not offered", run `other_field_denied(name, type, label,
  comodel)` on it; never loosen a privacy word to let one field through — add an exact name instead.
- **GQ32** (P5, 11 Dec): **two employee fields can carry the same label** (rize/payobook: `job_title`
  and `job_title_text` are both "Job Title" in English; their Vietnamese labels differ). The list
  shows both rows with the same words. Known limit; a label is the field's own, never invented.
- **GQ33** (P5, 11 Dec): **a field label in Title Case keeps its capitals in the route sentence**
  ("for the person's Job Title"): `_route_phrase` only lower-cases a name whose rest is already lower
  case (the P3 rule that protects "DEMO Site"). Platform field labels are usually Title Case, so most
  "Another field" groupings read this way until renamed. Changing the rule changes existing route
  words — a P3/P4 decision, not done in P5.
- **GQ34** (P5, 11 Dec): **running a base-commit suite from a snapshot directory** (`git archive` of
  one module placed earlier in `addons_path`) breaks the tests that read SIBLING modules by relative
  path (`pb_group` tests open `../pb_import_kit/...`): 3 errors that are artefacts, not base
  failures. Use a full detached worktree for a base run, or discount those three.
