# GROUPINGS — close-out

Programme 11 December 2026, phases P1–P5 (reports `GROUPINGS_P1_REPORT.md` … `GROUPINGS_P5_REPORT.md`,
ledger `GROUPINGS_LEDGER.md`, mock-up `docs/design/groupings-poc.html`).

## 1. What it is

A **grouping** splits the active people into **units** by one employee field ("Country of work" →
Indonesia, Vietnam, …). The departments' divisions are the built-in grouping, **Departments**. A
responsibility (HR lead, Budget holder, …) can be held per unit; an approval step can say "the Budget
holder for the person's country of work"; a workflow can start only for people in one unit.

## 2. What is live

| Phase | Where | Live state |
|---|---|---|
| P1 | Settings › Group › **Groupings** card, **Add a grouping** (3-step set-up) | released 11 Dec 10:17 am |
| P2 | Approvals › People & backups › **Split by** | released 11 Dec 2:45 pm |
| P3 | Route step picker: "[Budget holder] [for the person's country of work]", the per-unit table, **Try a person**, **Name the people** | released 11 Dec 2:45 pm |
| P4 | Workflow Studio › Start › **Only for matching records** › "Where the person sits"; "division" words become "unit"; Learn; **the switch goes on** | released 11 Dec 2:45 pm — switched ON in all five databases |
| P5 | Add a grouping › step 1 › sixth tile **Another field**: a searchable list of every other suitable employee field (strict deny list for private and technical fields), with "12 values / 40 people blank" before picking | ready in PENDING (pb_group 19.0.2.6.0); not released — finished outside release hours |

The switch is `ir.config_parameter` `pb_group.groupings`. The P4 upgrade of `pb_group` (19.0.2.5.0)
sets it to `'1'` on every database where it is ABSENT; a value somebody set (`'0'`) is kept. New
databases start with it on (`post_init_hook`). Nothing else about existing routes, holders or
workflows changes when it goes on: the built-in grouping shows today's division columns.

## 3. How to use it (5 lines)

1. Settings › Group › Groupings › **Add a grouping** → pick a field (e.g. Country of work), or
   **Another field** → find any other field on the employee record (e.g. Manager, Work Region) → merge or
   rename units if you like → **Create grouping**.
2. Approvals › **People & backups** › **Split by** the grouping → name one person per unit
   (an empty unit is covered by the whole-company person).
3. Approval Matrix › a route › People › a step: **Somebody's responsibility** → "[HR lead] [for the
   person's country of work]" → check the per-unit table, **Try a person** → Publish.
4. Workflow Studio › a workflow › Start › **Only for matching records** → Add a filter → "Where the
   person sits" › Country of work › is › Vietnam.
5. A request nobody can decide STOPS and says why (never skipped, never auto-approved); naming the
   person later lets the hourly re-try move it on.

## 4. Rollback (switch it off again)

Per database (repeat for `payobook`, `payobook_template`, `p0clone`, `rize`, `sudima`), then restart
the service — the value is cached per server process (ledger GQ6), so the restart is required:

```bash
for db in payobook payobook_template p0clone rize sudima; do
  sudo -u postgres psql -d "$db" -c "UPDATE ir_config_parameter SET value='0' WHERE key='pb_group.groupings';"
done
sudo systemctl restart odoo-server
```

What switching off does and does not do:

- Every screen hides groupings again (Groupings card, Split by, the step picker sentence, the
  workflow field list); the old Divisions card and the word "division" come back.
- **Published routes keep working**, including steps that look at a grouping (the engine never
  reads the switch). **Published workflows keep filtering** by the unit they name.
- A **draft route** holding a grouping step cannot be saved until that step is changed (it then
  shows as "The part of the business the request came from" / "… · by unit").
- A **workflow** that already has a grouping filter still shows it by name in its editor (so it can
  be read and removed) and can still be saved and published; no other workflow is offered groupings.
- The `'0'` is kept by every later upgrade (the migration only fills an ABSENT value).

## 5. Left out on purpose (owner: "later")

- Splits by two fields at once (e.g. country AND site).
- Dated unit changes (a person's unit is read as it is now, at the moment a request is sent).
- Converting existing "Choose by country of work" steps into grouping steps, and retiring the
  country step code — both kinds keep working side by side; new steps no longer offer the country
  tile while groupings are on.
- Groupings of things other than people; changing which grouping is "main".

## 6. Known limits

- **Stored route words** (GQ18, GQ20): a saved route's sentence is stored in English when saved;
  renaming a grouping or reading in Vietnamese does not change it until the next save. Workflow
  Studio's own route chips and sentence ARE translated (P4).
- **Route messages**: only the three grouping messages (`no_grouping`, `unknown_grouping`,
  `groupings_off`) are translated by code (P4). Every other route-check message is still English
  for a Vietnamese/Indonesian reader (GQ15) — open item 1.
- **Inbox facts**: the older country facts still print raw codes in the request drawer (GQ17).
- **A unit merged away** after a workflow names it: that filter is false for every comparison (the
  workflow stops starting for anyone, never for everyone), Review says "A filter names a unit that
  no longer exists" and the summary reads "a unit that no longer exists". The designer picks the
  merged unit and publishes again. Renaming a unit needs nothing (the filter stores the unit key).
- **Headcounts** ("8 of 30 people match today", unit chips) count the group's companies, narrowed
  by who sees what; a workflow belongs to one company.
- `pb_group` has no Indonesian catalogue: the Group screen's grouping words show in English for an
  Indonesian reader (pre-existing for the whole Group screen).
- The ⌘K row and the Settings card now say "Groupings" / "how your people are split" in both states;
  after a rollback they still open the Group screen on the (then visible) Divisions card.

- **Another field (P5)**: the list is the fields that pass the deny list in `pb_group/models/pb_grouping.py`
  (`OTHER_DENY_NAMES`, `OTHER_DENY_WORDS`, `OTHER_DENY_MODELS`; whole words of the technical name and the
  English label, GQ31) AND that the person setting up may read: a group administrator without HR rights
  does not see the five HR-only ones (Absence policy family, Attendance calculation policy, Contract
  Type, Safety training group, Trial period). Two fields are both called "Job Title" (GQ32); a Title
  Case label keeps its capitals in the route sentence ("for the person's Job Title", GQ33). A grouping
  whose field is later added to the deny list is shown as "This field was removed" and places nobody.

## 7. Suggested first set-up for the rize tenant (SUGGESTION ONLY — nothing was created)

Read-only look at rize on 11 Dec: active people by Country of work — Indonesia 137, Vietnam 70,
India 30, Singapore 2, none 4; 4 active divisions; 1 workflow; 0 blocked requests.

1. Settings › Group › Add a grouping › **Country of work** → four units (Indonesia, Vietnam, India,
   Singapore); 4 people "No value" — fill their Country of work first or leave them on the
   whole-company person.
2. People & backups › Split by Country of work → name the **HR lead** for each country (the
   whole-company HR lead stays as cover).
3. Time off / Other request routes: change the HR step to "HR lead **for the person's country of
   work**", Try a person from each country, publish.
This is for the rize administrators (or the owner) to do in the screens; no grouping, unit,
holder or route was created in any live database by this programme.

## 8. Open items

1. Translate every route-check message (not only the grouping ones) and the stored route sentence
   (GQ15, GQ20) — a facade map by code for all codes, and a translated server sentence.
2. Learn: the Workflow Studio filter and the step picker are taught in watch-only steps of "Change an
   approval route" (the practice copy does not draw People & backups, the step picker or the
   workbench); anchors `am-splitby`, `am-say`, `am-unittab`, `am-try`, `am-unitacts`, `gp-groupings`
   are laid and reserved for a later practice copy.
3. Indonesian catalogue for `pb_group` (whole Group screen).
4. Decide whether the backend list "Divisions" (technical menu, `pb_group.action_pb_division_records`)
   should be renamed or hidden; it is not on the four screens.
5. Post-release: first look at rize/payobook People & backups with the owner (gap counts are listed in
   `GROUPINGS_P4_REPORT.md` §5).
6. P5: decide whether route sentences should lower-case Title Case field labels (GQ33), and whether one of
   the two "Job Title" fields should be hidden from the list (GQ32).
