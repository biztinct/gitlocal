# GROUPINGS P4 — report

Implemented by Opus, 11 December 2026. Spec: `GROUPINGS_P4_HANDOVER.md` (§8 addendum applied).
Ledger: `GROUPINGS_LEDGER.md` (GQ22–GQ27 added). Close-out: `GROUPINGS_CLOSEOUT.md`.

## 1. What was built

`pb_lifecycle` 19.0.1.22.5 → **19.0.1.23.0**, `pb_group` 19.0.2.4.0 → **19.0.2.5.0** (the migration that
switches groupings on), `pb_approval_config` 19.0.1.13.0 → **19.0.1.14.0**, `pb_learn` 19.0.20.13.42 →
**19.0.20.13.43**. `biz_approval_workflow` is unchanged in P4 (still 19.0.1.11.0 from P3).

| File | What |
|---|---|
| `pb_lifecycle/models/workflow_definition.py` | `GROUPING_PREFIX` (`grouping:`), `NO_UNIT` (`none`), `is_grouping_rule`; `matches` hands a grouping term to `_grouping_matches` (fact = person's unit key, None = no person, or `{key, gone}`; a term naming a gone unit is false for every comparison); `native_domain` widens a filter holding a grouping term (`_widened`: dropped from an "all" group, an "any" group holding one becomes true) and takes the ORIGINAL branch for every other filter; `validate(..., scope_fields=None)` lets the START filter alone name extra fields |
| `pb_lifecycle/models/workflow_studio.py` | three hooks with neutral defaults: `_scope_extra_fields`, `_scope_facts`, `_scope_meta_extra`; `_validate` passes the extra fields; `_rule_words` names extra fields and shows a missing choice by the field's `missing` words |
| `pb_lifecycle/models/workflow_models.py` | `pb.workflow.event._process` checks the start filter against `_scope_facts(...)` (the run keeps the record's own facts) |
| `pb_lifecycle/models/workflow_groupings.py` (new) | the offer (`metadata['groupings']`, switch on + record about a person only), `_grouping_subject_ok` / `_grouping_employee` (the record itself, its `employee_id`, else `_workflow_subject()['employee']`), runtime unit key (`scope_key_for` under sudo; on a read-only cursor a look-up that never creates a unit), Review checks `grouping_gone` / `grouping_comparison` / `grouping_value` / `grouping_unit_gone`, plain words, an exact "Would start for N records" for scheduled workflows; `pb.grouping._grouping_in_use` gains "Workflows: …" |
| `pb_lifecycle/models/workflow_route_words.py` | addendum 1: a grouping step reads "Budget holder · by country of work" (chip) and "the Budget holder for the person's country of work" (sentence), translated, word for word Approvals' English |
| `pb_lifecycle/static/workflow/{conditions,app,actions}.js`, `style.css`, `index.html` | "Only for matching records" uses `scopeFields()`; the field select gets two groups "Where the person sits" / "This record" only when groupings are offered (otherwise the same HTML as before); is / is not / is one of; a gone unit is shown by name; "8 of 30 people match today."; cache-busting `?v=grp-p4` |
| `pb_group/hooks.py`, `migrations/19.0.2.5.0/post-switch-on.py` (new) | `switch_on_groupings(env)`: `pb_group.groupings` = '1' when ABSENT, any value kept; run by the migration and by `post_init_hook` |
| `pb_group/models/pb_grouping.py` | addendum 2: `_display_name_for_screen` (and so the Split by pills, the People & backups headers/banners, the Group tiles, the Workflow Studio field list) reads a grouping still named after its field in the reader's language — the same helper `_route_phrase` now uses |
| `pb_group/static/src/{xml/group_room.xml,js/group_room.js,js/group_palette.js}`, `models/pb_group_room.py`, `models/pb_group_visibility.py`, `models/pb_group_room_groupings.py` | wording sweep (§3 below); with groupings on the old Divisions card is the built-in grouping's own unit editor, drawn only while "Edit units" on the Departments tile has opened it (Done closes it), never a second list; ⌘K "Divisions" opens it the same way; anchor `gp-groupings` |
| `pb_lifecycle/models/workflow_groupings.py` (`metadata`) | after a rollback a workflow that already has a grouping filter still gets THAT grouping in its field list, so the filter shows by name and can be removed (commit `038776fab`) |
| `pb_approval_config/models/matrix_facade.py` | addendum 3: `_route_words` translates `no_grouping`, `unknown_grouping`, `groupings_off` by code in `save_draft` and `publication_preview`; route narrowing level "Division" → the built-in grouping's name while on |
| `pb_approval_config/static/src/{js/picker_drawer.js,xml/builder.xml,xml/people.xml}` | addendum 4: one msgid "Nobody works here yet."; addendum 5: anchors `am-say`, `am-unittab`, `am-unitacts`, `am-try`, plus `am-splitby` |
| i18n | by hand, three markers each (GQ2, GQ10, GQ22): `pb_lifecycle` vi + id 17 new msgids (no `.pot` in that module); `pb_group` pot + vi 35 new msgids, 10 existing entries gained the occurrence of their new place, 3 Vietnamese msgstr made neutral (no id catalogue in `pb_group`); `pb_approval_config` pot + vi + id 4 new, the old "Nobody works here yet" removed |
| Learn | `docs/tutorial_poc/author/data.js` three watch steps in "Change an approval route" (Split by; the right person for each unit; workflows can use groupings); `anchors.json` six new product anchors (reserved) and `gp-divisions` re-described; practice copy of the Group header says "groupings"; `gen_learn_data.py` run (vi_VN.po md5 unchanged, `--check` clean) |
| `pb_lifecycle/tests/test_groupings_p4.py` (new) | handover cases + addendum items (12 tests) |

### Payload / data shapes

- Condition: `{'field': 'grouping:<pb.grouping id>', 'op': 'eq'|'ne'|'in', 'value': 'unit:<id>'|'division:<id>'|'none'}` (`'in'` takes a list).
- `metadata(model)['groupings']` (only when on and the record is about a person): `[{key, label, type: 'selection', group: 'grouping', options: [[key, label]…, ['none', 'No <grouping>']], people: {key: n}, total, missing}]`, built-in first.

### Deviations from the handover (and why)

1. **No unit is `'none'`, not `''`.** `''` is "a rule still being written" for the summary and the
   "When …" line, and the value of the select's "Choose…" (GQ26).
2. **Switch-on for new databases is `post_init_hook`, not a `noupdate` data file.** A noupdate record
   is still created on `-u` when its xml id is new, so it would clash with or override a value set by
   hand (GQ24). Same function as the migration: absent → '1', anything else kept.
3. **A merged-away unit is not followed to its new unit** — P1/P2 do not record where a merged unit
   went (its values move, the unit is archived). The handover's fallback applies: the term is false
   for EVERY comparison (also "is not", so never "everyone"), Review blocks publishing with "A filter
   names a unit that no longer exists. Choose another unit.", and the summary says so. A grouping put
   away or whose field was removed behaves the same ("grouping_gone").
4. **Runtime never reads the switch** (same promise as P3's routes): a workflow published while on
   keeps filtering after a rollback; only the OFFER in the field list is switched. Validation does not
   read the switch either, so such a draft can still be published after a rollback.
5. **Which record types are offered the filter**: `hr.employee`, any type with an `employee_id` to
   `hr.employee`, and any type with `_workflow_subject` (127 types on the local copy). Hiring's
   applicant has a stored `employee_id` (the person once hired), so it is offered too; a candidate not
   hired yet is "in no unit" (GQ27).
6. **The grouping field is offered on the START filter only** ("Only for matching records", as D6
   and the mock-up say), not in "Only when…", path rules or waits; elsewhere it is refused as before
   ("Choose an available value and comparison.").
7. **Comparisons: is / is not / is one of** (the handover's three). "Is not one of" is not offered.
8. **Wording sweep: flag-on branches** for every Group-screen string that says "division", not one
   neutral wording, because the flag-off screen still IS the divisions screen (rollback). Exceptions
   that are neutral in both states: the ⌘K row ("Groupings") and the Settings card line
   ("… and how your people are split."), and three Vietnamese msgstr ("Create them", "Departments in
   it", "Where it sits") that said "khối" although the English did not.
9. **Learn**: watch-only steps (no practice copy of People & backups, the step picker or the
   workbench exists to point at); the six new anchors are laid on the product and `reserved`.
10. **Server check on a copy of p0clone, not rize.** `ops/claude_clone.sh` — the owner-sanctioned
    clone tool — copies ONLY from `p0clone` (its rails refuse rize, a production database). The rize
    data shape was read read-only instead (close-out §7).

## 2. Tests

| # | Case | Result |
|---|---|---|
| 1 | is / is not / is one of / "none" on three DEMO people (North, South, no zone); a record about nobody: false for is / is one of, true for is not; the Try it out value form | pass |
| 2 | `hr.version` (a contract) matches by its employee; generic request offered; `metadata('hr.employee')['groupings']` shape (built-in first, `none` last, headcount); `res.partner` not offered | pass |
| 3 | `native_domain` widens ("all" drops the term, "any" with a term → []); end to end: a workflow "when an employee is created, DEMO Zone is North", two employees created → two events, North started, South excluded; the generated rule's domain has no grouping term; summary "Records where DEMO Zone is North" | pass |
| 4 | a filter without a grouping takes the original branch (exact domain), `_scope_facts` returns the same dict object, no extra fields. **Plus cross-commit compares** (below) | pass |
| 5 | North merged into South: Review `grouping_unit_gone`, summary "a unit that no longer exists", is / is not both match nobody; a unit of another grouping refused | pass |
| 6 | `archive_grouping` refuses "… Workflows: DEMO P4 workflow …"; after the filter is removed it is put away; a put-away grouping in a filter → `grouping_gone`, matches nobody | pass |
| 7 | switch off: no `groupings` key, `fields` identical to switch on, no grouping key in `fields`; a workflow that already has a grouping filter gets that one grouping only; published filter still filters; a grouping filter on `res.partner` → `bad_filter` | pass |
| 8 | template scan: every "division(s)" text in `group_room.xml` sits in a `t-else` beside `t-if="groupingsOn"`; none in People & backups / builder / matrix templates or the workbench `_t()`; `_visibility_kinds()` says "One unit"; no route narrowing label says "Division"; Chrome below | pass |
| 9 | absent → '1'; second run → no change; explicit '0' kept by the migration file itself; absent again → '1' | pass |
| 10 | every new msgid in its catalogues with `#. module:`, `#. odoo-python`/`#. odoo-javascript`, `#: code:` and a msgstr without "Odoo"; old "Nobody works here yet" gone; the workbench word list serves the new words | pass |
| 11 | addendum 1+2: Studio's route chips and sentence for a grouping step equal Approvals' English; "for this area" gone; a vi reader gets the field's Vietnamese label for an untouched name, a typed name kept | pass |
| 12 | addendum 3: `_route_words` leaves English and other codes alone, translates `unknown_grouping` for vi | pass |
| L | Learn: `gen_learn_data.py --check` clean, `test_step_shape` 0 failed, `test_scenario_rules` ok, `check_contract` the same 4 failures as the base commit; anchors resolve on the live screens (Chrome probe: `gp-groupings`, `gp-divisions`, `am-splitby`, `am-say`, `am-unittab`, `am-unitacts`, `am-try` all found) | pass |

**Cross-commit compares (base `731806a15` vs P4)**:
- the pure module, 4,004 start filters (4,000 random, every operator, nested groups, plus every saved
  definition found in the local walk databases), three random fact sets each: `matches`,
  `native_domain` and `validate` identical — 0 mismatches in 12,012 match checks;
- Workflow Studio `metadata()` for all 428 record types: switch off → byte-identical to base;
  switch on → `fields` identical for all 428, the only change is the added `groupings` key on the
  127 types about a person.

**Suites** (local, copies of `grp4_base` = `tf2_p7_walk` upgraded to the base commit):
| Run | Tests | Failed + errors | Same as base? |
|---|---|---|---|
| base `731806a15`: `biz_approval_workflow`, `pb_approval_config`, `pb_group`, `pb_lifecycle` | 519 | 6 + 1 | — |
| base `731806a15`: `pb_learn` | 455 | 17 + 2 | — |
| P4 (all five modules in one run; code of `3d54d0c93` except three Group-screen wording fixes made while it ran — covered by the final run below) | 986 (974 + 12 new) | 23 + 3 | **yes**: the same 26 tests, their assertion texts hash identically (paths and numbers normalised) |
| P4 final (`038776fab`): all of `pb_group`, `TestGroupingsP4`, `TestGroupingsRoute`, `TestGroupingsPeople`, `TestWorkflowStudio`, `TestVietnameseIsComplete`, `TestAnchorRegistry` | 274 | 5 + 0 | yes (all five in the base set, identical texts) |
| P4 final, `TestGroupingsP4` after the last change | 12 | 0 | — |

The 26 known red tests are the GQ3 set (seed re-run counts, two hard-coded colours, three Vietnamese
catalogue checks, the inbox `test_u10` error), `test_wf2p5b_p1_english_is_byte_identical` and 19 in
`pb_learn` (anchor `gr-forms` missing from `pb_govt_reports`, coach/feature-gate/lesson-door/node-suite
checks) — all present at the base commit with the same messages. The P4 run is the second one: a
first run was thrown away because a `git stash` in the worktree overlapped its upgrade (GQ25).

## 3. Strings changed (user-visible)

With groupings ON (the OFF screen keeps today's words; English → English):

| Where | Before | Now |
|---|---|---|
| Group header | The companies, currency and divisions every report and plan will use. | The companies, currency and groupings every report and plan will use. |
| Group "set up" list | **Divisions** — the parts of the business that do not stop at a company border. | **Groupings** — ways to split your people into units, across every company. |
| Old Divisions card (now Departments › Edit units) | Divisions / One part of the business, across every company… | *Departments* (the built-in grouping's name) / Its units. Attach a department at the top and everything under it comes too. + **Done** |
| same card | Suggest divisions · Add a division · No divisions yet · We can propose one for each… · Suggest divisions from your departments · Not in a division | Suggest units · Add a unit · No units yet · We can propose a unit for each… · Suggest units from your departments · Not in a unit |
| Unit drawer / dialogs | people in this division today · Add a division · Divisions we can make from your departments · A division with this name already exists — … · of them move out of another division · (screen-reader) Division / Suggested divisions | people in this unit today · Add a unit · Units we can make from your departments · A unit with this name already exists — … · of them move out of another unit · Unit / Suggested units |
| Messages | Division saved. / added. / put away. · Give the division a name first. · Divisions created from your departments. · … may already be in this division. · That division is no longer here. · Pick a division and a department first. | Unit saved. / added. / put away. · Give the unit a name first. · Units created from your departments. · … may already be in this unit. · That unit is no longer here. · Pick a unit and a department first. |
| Who sees what | One division · One division, in whatever company it sits in. · Limit a division head to their division… · %(name)s sees the %(what)s division only. · You are seeing the %(what)s division only. · one division · Pick the division they see. · Add a division, or add a company… · (preview) Divisions | One unit · One unit, in whatever company it sits in. · Limit a unit head to their unit… · … unit only. · … unit only. · one unit · Pick the unit they see. · Add a unit, or add a company… · Units |
| Grouping set-up refusal | … Change its divisions on the Divisions card. | … Change its units with Edit units on its tile. (only reachable while on) |
| Approval route "narrow to" level | Division | the built-in grouping's name (Departments) |

In both states: ⌘K row "Divisions" → "Groupings"; Settings card "… and your divisions." → "… and how
your people are split."; "Nobody works here yet" → "Nobody works here yet." (one msgid). Vietnamese
only: "Tạo các khối này" → "Tạo các mục này", "Các phòng ban trong khối" → "Các phòng ban trong đó",
"Khối này nằm ở đâu" → "Nằm ở đâu".

New (Workflow Studio): "Where the person sits", "This record", "%(n)s of %(total)s people match
today.", "No <grouping>" / "In no unit", the four Review messages, "a unit that no longer exists",
"A grouping that was put away", "Workflows: %s"; route words "%(role)s · by %(grouping)s", "the
%(role)s for the person's %(grouping)s". Approvals: the three grouping route messages in vi / id.
Learn: three lesson steps (EN + VI); the practice Group header. No new string contains "Odoo".

## 4. Chrome

Headless Chrome over CDP from Node 24 (GQ9), console listener on every page (errors, warnings,
exceptions): **no console message on any page** in any run below. Phone width = 390 px emulated.

**Local** (`grp4_ui` = copy of `tf2_p7_walk` upgraded to P4; the migration set the switch to '1';
DEMO admins EN/VI; Budi Santoso → Indonesia, Ananya Rao → Vietnam):

1. Settings › Group, EN 1500: cards `group, rates, groupings, who` — no separate Divisions card, no
   "division" anywhere; **Add a grouping** → tile **Country of work** → Next → **Create grouping**
   (all clicked) → tiles "Departments · Main" and "Country of work · Indonesia 8 · Singapore 1 ·
   Vietnam 4 · No value 17"; **Edit units** on Departments opens its unit editor "Departments — Its
   units… · Done · Suggest units · Add a unit · No units yet · Suggest units from your departments";
   **Done** closes it. Who sees what: "Limit a unit head to their unit…".
2. Approvals › People & backups: **Split by** Departments / Country of work / New grouping →
   Country of work → headers Whole company · Indonesia · 8 · Singapore · 1 · Vietnam · 4 → Budget
   holder × Indonesia **Name somebody** → picker → DEMO P7 Walk admin → **Save** → cell shows them.
3. Approval Matrix › Other request › People › step: **Somebody's responsibility** → "[Budget holder]
   [for the person's country of work]" → table "Indonesia · 8 → DEMO P7 Walk admin; Singapore,
   Vietnam, No country of work → Nobody — requests would stop" (no whole-company holder in this
   copy, on purpose) → **Try a person** Budi → "Budi Santoso's request goes to DEMO P7 Walk admin
   (Budget holder for Indonesia)." → Use this → sentence and chip "Budget holder · by country of
   work" → Review › Check them all → Publish with the confirmations → "Published."
4. **Budi sent a request in → seat DEMO P7 Walk admin**, frozen unit Indonesia; Ananya's request
   (Vietnam) **stopped** with "Nobody is the Budget holder for Vietnam, and nobody is named for the
   whole company." (D4).
5. Workflow Studio: a DEMO workflow on Other request "when created" with one task (made by RPC), then
   **in the screen**: Start › Add a filter → field select with groups "Where the person sits:
   Departments, Country of work" / "This record: …" → Country of work → is → Indonesia → "8 of 30
   people match today." → saved; header "When an other request is created, for records where
   Country of work is Indonesia". Published and switched on by RPC. Budi and Ananya each sent a
   request: **the workflow started for Budi's only** (event done, run waiting; Ananya's event
   "Filtered out").
6. VI 1500, EN 390, VI 390 on screens 1, 2, 3 and 5: all Vietnamese ("Người đó thuộc đâu", "Hồ sơ
   này", "là / không phải là / là một trong", "Hôm nay 8 trên 30 người khớp.", "Chia theo · Phòng ban ·
   Quốc gia làm việc", "Phòng ban — Các nhóm của nó…"), no "khối" (the first VI run found three
   shared Vietnamese strings and the empty-state line that still said "khối" — fixed and re-walked),
   no page wider than the screen. The route sentence shown after a save is still English
   (pre-existing, GQ20, open item).
7. Switch off on the copy (restart, GQ6): Group screen exactly as before (Divisions card, "The
   companies, currency and divisions…"); the workflow's filter still reads "Country of work is
   Indonesia" (found and fixed here: the editor first showed "Choose a field" — commit `038776fab`).
8. Lesson anchors on the live screens: `gp-groupings`, `gp-divisions`, `am-splitby`, `am-say`,
   `am-unittab`, `am-unitacts`, `am-try` all found.

**Server clone** (`ops/claude_clone.sh` from `p0clone` — deviation 10 — final commit `038776fab`,
upgrade `biz_approval_workflow,pb_group,pb_approval_config,pb_lifecycle,pb_learn`): **0 ERROR /
CRITICAL** in the upgrade; versions 19.0.1.11.0 / 19.0.2.5.0 / 19.0.1.14.0 / 19.0.1.23.0 /
19.0.20.13.43; **switch absent before → '1' after** (the migration on real copied data); jobs off;
gap cells on the built-in People & backups view: switch off 0, on 0; blocked requests 2 (inherited).
Clone-only DEMO fixtures (two DEMO admins EN/VI, Country of work on 8 employees, two DEMO askers).
The whole journey again in the screens as locally: Add a grouping → Country of work (Indonesia 4 ·
Singapore 1 · Vietnam 3 · No value 4) → Budget holder for Indonesia named in People & backups → step
"[Budget holder] [for the person's country of work]", Try a person → "Walk Person 2's request goes
to DEMO P4 Admin (Budget holder for Indonesia)." → published → **the Indonesia asker's request seated
DEMO P4 Admin, the Vietnam asker's request stopped and said why** → Workflow Studio filter set in the
screen ("4 of 12 people match today.") → published → **started for the Indonesia asker only**. VI
1500, EN 390, VI 390 on all four screens: Vietnamese throughout, no sideways scroll, console clean;
anchors all found. The clone's own log shows only missing pictures (its filestore is not copied —
favicon / avatars, `FileNotFoundError`), no error from these modules. **Clone dropped** (service
inactive, database gone, `/tmp/claude-clone` removed, START/DONE in `/opt/deploy-notes.md`); local
server stopped, local copies dropped, screenshots deleted.

## 5. Release

**Not released.** Work finished at about 2:30 pm Sydney on Friday 11 December, after the 12:59 pm close
of the release window (next window: Saturday from 12:00 am, weekends all day). The PENDING row is added
and marked **ready** (tier `normal`; modules `biz_approval_workflow`, `pb_group`, `pb_approval_config`,
`pb_lifecycle`, `pb_learn`; five databases). Because the P2 and P3 rows are still ready, the next
releaser takes all three (and every other ready row) in one combined release — and **that release
switches groupings on for real users** (the migration sets the switch where it is absent).

After release, on each of `payobook`, `payobook_template`, `p0clone`, `rize`, `sudima` (handover §6):
versions (biz_approval_workflow 19.0.1.11.0, pb_group 19.0.2.5.0, pb_approval_config 19.0.1.14.0,
pb_lifecycle 19.0.1.23.0, pb_learn 19.0.20.13.43); `pb_group.groupings` = '1'; tree hashes; the hourly
re-try job active once; `state='blocked'` requests before and after (read before the release: payobook
1, rize 0, sudima 0, p0clone 2, payobook_template 0); People & backups gap count on the built-in view
before (switch absent) and after (on) — expected equal or lower (P2 narrowed the rule); a read-only look
at Settings › Group, People & backups, one route and Workflow Studio on payobook with the QA login.
Rollback: `GROUPINGS_CLOSEOUT.md` §4. Per-database before/after numbers: not applicable (no release).

## 6. Commits on 19.1

- `12d72ed74` GROUPINGS P4: Workflow Studio start filter can look at a grouping
- `0e205e4a2` GROUPINGS P4: "division" becomes "unit" while groupings are on; one name per grouping
- `64f7e1c65` GROUPINGS P4: switch groupings on (pb_group 19.0.2.5.0)
- `3d54d0c93` Learn: groupings in approvals and workflows (GROUPINGS P4)
- `038776fab` GROUPINGS P4: after a rollback a workflow still shows its own grouping filter
- GROUPINGS P4: report, close-out, ledger GQ22–GQ27 and the pending row — see git log
