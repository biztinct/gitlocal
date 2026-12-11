# GROUPINGS P4 — workflows filter by grouping, wording, lessons, switch on, close out

Read `GROUPINGS_LEDGER.md` (decisions, rules §5, facts §6, every GQ entry), then the P1, P2
and P3 reports (a report wins over a handover about what exists). Visual + wording
reference: `docs/design/groupings-poc.html`, tab 5 ("Use it in a workflow") and tab 2.

## 1. Scope

1. **Workflow Studio**: "Only for matching records" offers every live grouping as a field
   ("Where the person sits" → Country of work, Departments, …) with the units as the values.
2. **Wording sweep**: with the flag on, the old "Divisions" card and every screen label that
   says "division" for this concept reads "grouping"/"unit" (the built-in one is
   "Departments"). Technical names (`pb.division`, `division:<id>`) do not change.
3. **Lessons**: Learn content, anchors and replicas for the three changed screens.
4. **Switch on**: a migration sets `pb_group.groupings = '1'` in every database.
5. **Close-out doc** with open items.

### Binding non-goals

- No conversion of existing `area` / `country` steps and no removal of the country step
  code. No two-field groupings, no dated unit changes (owner: "later").
- No change to how workflows start for definitions that do not use a grouping condition:
  `matches` and `native_domain` results byte-identical for them.
- No new stored field on `hr.employee` or on any subject model.

## 2. Verified plumbing (do not re-derive)

`pb_lifecycle`:
- `models/workflow_studio.py`: `_source_fields` (:78-92) builds the field list offered for
  conditions; `_facts` (:94-103); `_scope_summary` (:506-541) writes the plain summary of the
  conditions.
- `models/workflow_definition.py`: `matches` (:233-271) evaluates conditions in Python on a
  record; `native_domain` (:280-299) turns conditions into a search domain for the trigger —
  a condition it cannot express must WIDEN the domain (drop the term) and leave the exact
  check to `matches`.
- `_workflow_subject()` — duck-typed way a subject record exposes its employee.
- Front end is a standalone iframe app under `static/workflow/` (`conditions.js`, `app.js`,
  `stages.js`) — NOT OWL; it has its own strings and its own translation handling. Read how
  an existing selection-type field renders its value picker and reuse it.
- `pb_lifecycle` does not depend on `pb_group` today. Check the manifests: if adding the
  dependency creates a cycle, use the same registry-hook pattern as P3's
  `register_grouping_provider` (already in `biz_approval_workflow`) or a soft lookup
  (`'pb.grouping' in self.env`).

`pb_group`: resolver API on `pb.grouping` — `scope_options()`, `scope_key_for(employee,
on_date)`, `unit_label(key)`, `groupings_on(env)`, `_grouping_in_use(grouping)` (list of
plain sentences; P2 adds holders, P3 adds routes — append workflows). Old card anchor
`gp-divisions` on `static/src/xml/group_room.xml`.

Learn: `pb_learn/static/src/anchors.json`; lesson source `docs/tutorial_poc/author/data.js`
(`sc_schemes`, `sc_matrix`); generator `tools/gen_learn_data.py` (the generator WIPES
`pb_learn` data and rewrites it — run it exactly as the last Learn refresh did; read memory
of that in the ledger/GQ entries and `pb_approval_config/learn_manifest.py`).

## 3. Design

### 3.1 Workflow condition on a grouping

- Virtual field name `grouping:<id>` of type selection; label = grouping name; values =
  `scope_options()` keys + labels, plus "No value". Offered only when the subject model can
  give an employee (`_workflow_subject()` or the model is `hr.employee`) and the flag is on.
  Group the entries under the heading "Where the person sits".
- Operators: "is", "is not", "is one of". Stored like any other condition, with the unit
  KEY as the value (`unit:12` / `division:3` / `''`), so renames do not break it.
- `matches`: resolve the record's employee, `scope_key_for(employee)`, compare. No employee
  → the condition is false for "is"/"is one of" and true for "is not".
- `native_domain`: skip grouping terms (widen). Confirm the trigger path always runs
  `matches` after the domain search; if some path trusts the domain alone, make it call
  `matches` when the definition has a grouping term.
- `_scope_summary`: "Country of work is Vietnam".
- A condition pointing at a unit that was merged away: resolve through the merged-into unit
  if P1/P2 record it; otherwise the summary says "a unit that no longer exists" and the
  Studio flags the workflow as needing attention — never a crash, never a silent match-all.
- `_grouping_in_use`: append workflows that use the grouping, so it cannot be put away.

### 3.2 Wording sweep (flag on)

Grep user-visible strings (xml, js, py `_()`/`string=`/`help=`, po) in `pb_group`,
`pb_approval_config`, `pb_lifecycle`, `pb_learn` for "division". For each: if it names this
concept, show the new word when the flag is on. Where one string serves both states, prefer
a single neutral wording that is right in both (fewer branches) — e.g. the role scope
"its part of the business". The Settings › Group "Divisions" card becomes the built-in
grouping's card inside the Groupings list (per the mock-up, tab 2) — it must not appear
twice. List every string changed in the report.

### 3.3 Lessons

Update or add lessons + anchors + replicas for: Settings › Group › Groupings ("Add a
grouping"), Approvals › People & backups ("Split by"), the step picker sentence, and the
Workflow Studio condition. Follow the standing rule "a screen change updates its lesson".
English and Vietnamese.

### 3.4 Switch on

- `pb_group` migration (post) sets `pb_group.groupings = '1'` if not already set to
  anything (do not overwrite an explicit '0'). New databases: data file with `noupdate`.
- After the switch nothing about existing routes or holders changes: the built-in grouping
  shows today's columns; verify per database that `get_people()` gap COUNT on the built-in
  view is ≤ the count before the switch (P2 narrowed the rule) and list the numbers.

### 3.5 Close-out

`docs/handovers/groupings/GROUPINGS_CLOSEOUT.md`: what is live, how to use it (5 lines),
what was left out (two-field splits, dated changes, converting old country steps, retiring
the country step), known limits, and suggested first set-up for the rize tenant (a "Country
of work" grouping) — as a SUGGESTION ONLY; do not create groupings or name people in any
live tenant.

## 4. Safety rails

- Never create, change or delete groupings, units, holders, routes or workflows in a live
  database. The only live data change is the flag.
- Before the release, on a server clone of `rize` with the flag on: open Settings › Group,
  People & backups, one route in the builder, Workflow Studio; console clean; drop the clone.
- Rollback is the flag: `'0'` + restart hides everything. Write the exact command in the
  close-out.

## 5. Numbered test cases

1. Condition `grouping:<id> is unit:X` matches an employee in X, not one in Y, not one with
   no value; "is not" and "is one of" likewise.
2. Subject model reached through `_workflow_subject()` (e.g. a leave or a contract) matches
   by its employee; a model with no employee does not offer the field.
3. `native_domain` for a definition with a grouping term returns the widened domain; the
   trigger still starts only for matching records (end-to-end start test).
4. Definitions without grouping terms: `matches`/`native_domain` equal the base commit.
5. Merged-away unit in a condition: no crash, flagged.
6. `archive_grouping` refuses while a workflow uses it.
7. Flag off: the Studio field list is identical to base.
8. Wording: with the flag on no user-visible "division" remains on the four screens (static
   scan test over the templates + a Chrome check); "Odoo" appears in no new string.
9. Migration: flag absent → '1'; explicit '0' stays '0'.
10. Translations present (pot, vi, id) for each new string, including the iframe app's own
    string table.
11. Lessons generate without error; anchors resolve on the live screens (anchor check tool).
12. (Chrome, flag on, local + server clone of rize) the whole journey: add a "Country of
    work" grouping → name an HR lead for one unit → build a route step "HR lead for the
    person's country of work" → preview → publish → submit a request → it lands with the
    right person → add a workflow "Only for … Country of work is <unit>" → it starts only
    for a matching person. 1500 px + 390 px, EN + VI, console clean.

## 6. Deploy / verify

Modules: `pb_group`, `pb_approval_config`, `pb_lifecycle`, `pb_learn` (+ any touched).
Tier `normal`. Release window and combined-release rule as ledger §5 rule 8 — take every
ready row (P2, P3 if still waiting). After release, on each of the five databases: versions,
flag = '1', hash check, blocked-request count unchanged, gap counts before/after, and a
read-only browser look at the three screens on payobook with the QA login.

## 7. Report back

As P3, plus the close-out doc, the per-database before/after numbers, and the list of
strings changed.

## 8. Addendum after P3 (read `GROUPINGS_P3_REPORT.md` §6 and ledger GQ14–GQ21; these override the text above)

Extra work items that P3 handed over — all in scope:

1. **Workflow Studio route words**: `pb_lifecycle/models/workflow_route_words.py` `_who_words`
   shows a grouping step as "… for this area". Add the `scope == 'grouping'` branch using
   `engine._grouping_names(definition)`; wording identical to the route sentence ("the
   <responsibility> for the person's <grouping>"). Test it.
2. **Grouping names in the reader's language** (GQ19): P3 made a grouping that still carries
   its field's default name read in the reader's language in the route builder. Apply the
   SAME helper to the "Split by" pills, the People & backups headers/banner buttons and the
   new Workflow Studio field list, so one grouping never shows two different names.
3. **Route messages in Vietnamese / Indonesian** (GQ15, GQ20): translate, on the facade side
   and by error code, the validation messages a user can meet for grouping steps
   (`no_grouping`, `unknown_grouping`, the "switched off" one). Do NOT undertake a general
   translation of every existing validation message or of the stored route sentence — record
   that as an open item in the close-out.
4. Merge the two near-identical strings "Nobody works here yet." / "Nobody works here yet"
   into one msgid.
5. Lesson anchors for P3's screen parts: `.pbam-say`, `.pbam-unittab`, `.pbam-try`,
   `.pbam-unitacts`.

Facts to rely on:
- Dependency chain is already `pb_lifecycle → pb_approval_config → pb_group`; `pb_lifecycle`
  may use `pb.grouping` directly. No new dependency, no hook needed.
- `scope_key_for(employee)` may CREATE a unit (a value seen for the first time). `matches`
  runs inside triggers: make sure that write is safe there (sudo, no access error for a
  low-rights user, no failure inside a read-only cursor — if the call site can be read-only,
  compute the key without creating and treat an unseen value as "no unit yet").
- `who.grouping` is a strict `int`.
- GQ14: never put loose words around a select in a template — whole translatable phrases.
- If the flag is switched off later, a DRAFT holding a grouping step cannot be saved until
  the step changes; published routes keep working. Say this in the close-out next to the
  rollback command.
- Versions at start: see each `__manifest__.py` on `origin/19.1`.

**Release and switch-on**: the migration that turns the flag on ships in this phase, so the
release of P4 IS the switch-on. Release only inside the Sydney window (Mon–Fri 1:00 am–
12:59 pm, weekends all day), taking every ready row (P2, P3 and other streams') in one
release. Outside the window do NOT release: mark the row ready and report — the orchestrator
will arrange the release. Before any release, the rize-clone journey (test 12) must have
passed on the final commit.
