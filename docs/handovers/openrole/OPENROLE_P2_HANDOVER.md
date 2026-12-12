# OPENROLE P2 — Stages: named templates, pick one, shape it for this role

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
plus every `OR` row added by P1), `OPENROLE_P1_REPORT.md` (what P1 actually built
— file names, the `api` object, the save loop, deviations), then
`OPENROLE_FACTS.md` §3 (all of it), §11, §12, §15, §16. Line numbers in FACTS were
read on `a52631b55`; P1 has moved some — open the code before changing it.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`). Mock-up reference
(read-only, never copy into the repo):
`/Users/adity/Documents/GitHub/gitlocal/docs/design/open-role-studio-poc.html`,
step 4 and its right-hand card.

Module: `pb_hiring` → next minor version (P1's + 0.1.0).

## 1. Scope

1. **Named stage templates.** A template with a name and a kind of role, not tied
   to a department or country ("Technical roles — 6 stages"). Talent lead makes,
   renames, removes them (OD4).
2. **Step 4 "Stages"** in the studio (first step of the group "From the kind of
   role"): pick a template; remove a stage for this role; add one back from the
   library; reset; talent lead: "Save as a new template".
3. **Kind of role → template** (DR6): the kind chosen on step 1 decides the
   template a studio-made role starts with.
4. The role remembers which template it started from.
5. Right-hand card "THE CANDIDATE'S JOURNEY".
6. **"Open with the usual set-up"** shortcut (OD3).
7. Three starter templates per company, so step 4 is never a single tile.
8. en + vi_VN + id_ID, tests, browser walk, release.

## 2. Binding non-goals

- **No per-role stage order, no per-role stage names, no role-only stage** (DR5).
  Order and names are the company's (`hr.recruitment.stage.sequence` / `name`).
  Do not touch `_pb_board_stages`, Advance, registers, filters.
- No change to the 17 product stages, `stage_add` / `stage_remove` /
  `stage_reorder` / `stage_rename`, or the country rule's "Stage set" behaviour
  for roles made by the other doors (`new_role`, `create`, plan-made).
- No interview details (P3): step 4 shows stages only.
- The board's "Show a hidden stage" on an open role stays talent-lead only (P6).
- The studio still edits only roles in `state='setup'`.
- No lessons / helper text (DR8).

## 3. Verified facts to build on (FACTS §3 — do not re-derive)

- A role holds a SET: `pb_visible_stage_ids` (`board_p1.py:152`); the board shows
  `id in set or pb_always_on`, ordered by the global sequence (`:192-199`).
- Template model `pb.hiring.stage.preset` (`board_p1.py:75-143`): `name`
  (translate), `company_id`, `department_id`, `country_id`, `stage_ids` (the
  OPTIONAL open stages only), `sequence`, `active`, `is_standard`,
  `scorecard_family` (`scorecards_p5.py:264-266`, no UI edits it today).
- A preset with no department and no country is never returned by `_match`
  (`:122-143`) and `preset_save` refuses to create one (`:1165-1166`); duplicate
  (company, dept, country) refused (`:1168-1171`). The three "DEMO … roles"
  presets on payobook already have that shape.
- Matching happens ONCE, in `create`, only when `pb_visible_stage_ids` is not in
  the create values (`board_p1.py:159-166`); chain = country rule's Stage set →
  dept+country → dept → country → Standard (`countries_f2.py:205-211`,
  `board_p1.py:168-180`).
- Every stage-shaping verb is `_require_write` (talent lead) — including the
  per-role `role_stages` (`board_p1.py:1002-1019`), which has no test.
- Optional stages = `pb_family == 'open'` and not `pb_always_on`; hidden by
  default: `reference`, `discussion_3` (`journey.py:45-47`). Stage meaning:
  `pb_meaning`. Typical days per stage: `_avg_days` (`board_p1.py:678-703`).
- Set-up screen today: preset matrix + add (dept/country) + remove + preview
  (`hiring_setup.js:239-288`, `hiring_setup.xml:104-145`); no rename UI.

## 4. Server

### 4.1 Data

| Change | Detail |
|---|---|
| `pb.hiring.requisition.pb_stage_preset_id` | new Many2one `pb.hiring.stage.preset`, `ondelete='set null'`, `copy=False`, string "Stage template" — the template the role started from. Filled for studio-made roles; left empty for existing roles (no backfill). |
| Named template | no new field: a preset with `department_id` and `country_id` both empty and `is_standard` False. Named templates are unique by (company, lower(name)) — enforce in the verb, not a SQL constraint (existing data). |
| Starter templates | `pb.hiring.stage.preset._ensure_starters(company)`: idempotent, called from `seed_journey` beside `_ensure_standard` and from a post-migration for every company that already has a Standard preset. Creates, only when the company has NO named template yet: **Technical roles** (`tech`), **Functional roles** (`non_tech`), **Field and operations roles** (`operations`). Stage sets: choose from the optional product stages in `STAGE_ROWS` (`journey.py:20-38`) so that Technical is a short loop (phone screen + a test/assignment stage if the product has one + two discussions), Functional is the longest (phone + three discussions + reference check), Field is the shortest (phone + one discussion). Put the exact keys in the report. Names get vi_VN / id_ID via `update_field_translations` like `_ensure_standard` (`board_p1.py:102-120`). Never renames or re-creates one a company edited or removed (remember "starters laid" in an `ir.config_parameter` per company, declared in `hiring_common.py` the usual way). |

### 4.2 Template verbs (talent lead)

Extend `_act_preset_save` (`board_p1.py:1148-1181`): a NEW preset with a
non-empty `name` and no department/country is accepted as a named template
(optional `scorecard_family`, `stage_ids`); refuse a duplicate name in the
company in plain words; editing accepts `name` (already) and `scorecard_family`.
Everything else unchanged; `preset_delete` already returns `saved` for Undo —
make sure `saved` round-trips `name` + `scorecard_family` for a named one.

### 4.3 Studio facade (`pb.hiring.role.studio`, P1's file)

| Method | Detail |
|---|---|
| `load` / `blank` add | `stages: {templates: [{id, name, kind, kind_label, count (always-on + its optional ones, open family only), usual: bool, scope: 'named'|'standard'|'matched'}], library: [{id, name, meaning, always_on, optional, on: bool, days: typical or False, busy: candidates of THIS role sitting there}], preset_id, preset_name, changed: bool, can_shape: bool}`. `usual` = the template the kind/department/country would give (§4.4). `changed` = the role's optional set ≠ the template's optional set. |
| `stage_plan(vals)` | saves nothing: for a kind + department + country returns the template that would be used and its stages (for the journey card before the role exists, and when the kind is changed on step 1). |
| `stages_save(role_id, stage_ids, preset_id=False)` | gate `_can_shape(role)` = `_can_write()` OR the role's `recruiter_id` is me OR I cover that recruiter (`_cover_scope()`), AND role in `setup`. Filters to open-family ids; always-on are implied; refuses an empty working set and refuses removing a stage where candidates of this role sit ("Move the 2 people in Phone screen first"). Writes `pb_visible_stage_ids` (6,0) and `pb_stage_preset_id`. Returns the `stages` block. Goes through the studio's normal save refusal shape (step `stages`). |
| `stages_reset(role_id)` | back to `pb_stage_preset_id`'s set (or the usual template when empty). |
| `template_from_role(role_id, name, kind=False)` | gate `_can_write()`; makes a named template from the role's current optional set; duplicate name refused; sets the role's `pb_stage_preset_id` to it. |

A recruiter who is not this role's recruiter sees step 4 read-only with the line
"Its recruiter or the talent lead can change the stages".

### 4.4 Which template a studio-made role starts with

In `save(False, …)` (create): work out the template FIRST and pass
`pb_visible_stage_ids` + `pb_stage_preset_id` + `scorecard_family` in the create
values (this skips the model's own matching). Order:

1. a named template of the company whose `scorecard_family` == the chosen kind
   (lowest `sequence`, then id);
2. otherwise the existing chain `_pb_default_stage_ids()` logic (country rule's
   Stage set → `_match` → Standard) — reuse it, do not copy it: factor a small
   helper on the role or preset that returns the PRESET (not only ids) for
   (company, department, country) and have `_pb_default_stage_ids` call it.

When the kind (or department/country) changes on step 1 of a draft whose stages
were NOT changed for the role (`changed` False): re-apply the usual template on
that save. If they were changed: keep them, and show on step 4 the quiet line
"The kind of role changed — Reset to use <template>".

Roles made by the other doors are untouched (their create passes no stages).

## 5. Client (P1's studio files; prefix `pbor-`)

- New step `stages` after `team`: group `optional`; pass
  `groups={{required: 'Required', optional: 'From the kind of role', finish: 'Finish'}}`
  through `_t` getters. Heading "Which stages will candidates go through?", lead
  "Start from a template, then remove what this role does not need."
  Status line: "<template> · 6 stages" / "<template> · changed for this role".
  A step the person has not opened shows `todo` "Suggested — check it"; visited →
  `done` (Add employee's "seen" pattern).
- Body, one card each:
  1. **Template tiles** (`GsChoiceTiles`): name, "6 stages", kind as the line;
     "Usual choice" tag on `usual`. Picking one replaces the role's stages (ask
     with `studio.confirm` only when `changed`).
  2. **This role's stages**: the stages in board order as a vertical list —
     number, name, meaning (one line, quiet), typical days when known. Always-on
     ones carry a lock icon and "Always there". Optional ones have a remove
     button (`aria-label` "Remove <stage> for this role"). Under the list:
     "Add a stage back" → the hidden optional stages with their meaning (add
     with one press). Quiet line: "From the template <name>" or "From the
     template <name> · changed for this role" + link "Reset". Saves on change
     (same save loop, `saved` indicator), Undo in the toast for a removal.
  3. For `can_template` only: "Save as a new template" (name + kind, in a
     `studio.confirm`-style in-page dialog or `GsRowPanel`), and a link "Manage
     templates" → Hiring set-up. Others see nothing here.
- Side card 2 on this step: **"THE CANDIDATE'S JOURNEY"** (`GsExample`): the
  stages as a vertical chain; "Play it" walks a dot through them (pure client
  animation, off under reduced motion); ONE big result: "About N days from
  applying to an offer" only when typical days exist for every working stage up
  to the offer; otherwise "No history yet — days appear after your first hires".
  Never invent a number (GS-15).
- **Shortcut (OD3):** from step `team` onward, when the three required steps are
  answered, the footer shows a second, outline button "Open with the usual
  set-up" (slot `footer-extra`) → `studio.go('check')`; hide the shell's own
  "Skip to the end" (`skip={{show: false}}`) so there are not two.
- Step `check`: add an `ok` row "Stages: <template> · N stages" (jump `stages`).
- Side card 1: add the fact "Stages".
- **Hiring set-up → stage templates card** (`hiring_setup.js/.xml`): "Add a
  template" offers a name (required when no department/country is picked) and a
  kind; the name of any non-Standard template is click-to-rename (same pattern
  as stage rename `hiring_setup.js:142-163`); a named template shows its kind.
  Keep the matrix, preview and Undo as they are.

## 6. Numbered tests (`tests/test_role_studio_p2.py`, tag `openrole_p2`)

1. `_ensure_starters` makes three named templates once; a second call makes
   none; after one is deleted it is not re-made; a company that already has a
   named template gets none.
2. `preset_save` as talent lead makes a named template (name only); duplicate
   name refused in plain words; as recruiter → AccessError.
3. `preset_save` edit renames and sets the kind; `preset_delete` → `saved` →
   `preset_save(saved)` restores name + kind + stages.
4. Old behaviour kept: a new preset with neither name nor dept/country is still
   refused; `test_stages_p1.py` passes unchanged.
5. Studio create with kind `tech` → the role shows the Technical template's
   stages, `pb_stage_preset_id` set, `scorecard_family == 'tech'`.
6. Studio create with a kind that has no named template → the old chain's
   stages (country rule's Stage set wins when set), `pb_stage_preset_id` = that preset.
7. Roles made by `_act_new_role` are unchanged (same stages as before P2).
8. `load().stages`: templates list has exactly one `usual`; library marks
   always-on and optional correctly; `changed` False on a fresh role.
9. `stages_save` as the role's recruiter removes one optional stage: the board
   set loses it; other roles and the template are unchanged; `changed` True.
10. `stages_save` as a different recruiter → AccessError; as talent lead → ok.
11. `stages_save` cannot remove an always-on stage (it stays on the board) and
    refuses an empty working set.
12. `stages_save` refuses removing a stage where a candidate of this role sits.
13. `stages_reset` restores the template's set; `changed` False.
14. `template_from_role` as talent lead makes a named template equal to the
    role's set; as recruiter → AccessError; duplicate name refused.
15. Changing the kind on an unchanged draft re-applies the new kind's template;
    on a changed draft keeps the stages.
16. `stage_plan` writes nothing.
17. `stages_save` on an open role is refused.
18. `checks()` has the Stages row; `open()` still works (P1 tests all pass).

Static (extend P1's static test): new strings in both catalogues; no `pbgs-`
restyle; icons exist; no vendor word.

Also run: `openrole_p1`, `recruit_p1`, `recruit_p3`, `rfit_f2` and the full
`/pb_hiring` suite old-vs-new on the same copy;
`pb_lifecycle` workflow-studio stage tests if that module is in your test DB
(`pb_lifecycle/tests/test_workflow_studio.py:1941-1983, 2529-2560`).

## 7. Verify, release, report

Same procedure as P1 §7 (local tests → browser walk as recruiter and talent
lead: every template, remove/add/reset, save as template, set-up rename, the
shortcut, a second recruiter's read-only view, widths, dark, vi, id, keyboard,
console clean → self-review → commits → server clone check (stored field) →
rebase, push `19.1`, PENDING row, `tools/release.sh risky pb_hiring pb_hiring`
with any other ready rows → post-release check on payobook → PENDING Released).
After release confirm on each of the five databases that every company with a
Standard template now has its three starters (a count per database in the
report — read-only SQL). **Do not release if anything failed.**

Report: `OPENROLE_P2_REPORT.md` — same headings as P1's, plus the starter
templates' exact stage keys. Ledger: new gotchas, phase-log row.

Final message: report path; "N of M" per tag + baseline; released? versions ×5;
deviations; owner decisions needed.

## 8. Addendum after the P1 report (2026-12-12) — THIS SECTION WINS over the text above

P1 is released (`pb_hiring` 19.0.2.32.0 ×5, run `pbrel-20261212-074728-74641`).
P2 version = **19.0.2.33.0**. Test tag `openrole_p2`; release as
`WHO=ClaudeOPENROLE tools/release.sh risky pb_hiring pb_hiring`.

1. **As-built names are in `OPENROLE_P1_REPORT.md` §1** — the facade and gate
   (`_gate()`, `check_access`, company ∈ `env.companies`, `_require_recruit(req)`),
   the client files (`role_studio.js` root `PbRoleStudio`, `role_studio_steps.js`
   one component per step + the `api` object, `role_studio_words.js` `_t`
   getters), the save loop and the static test file. Extend these; add no
   parallel structure. New step component `StepStages`.
2. **§4.4 order is changed — a tenant's own country set-up is never overridden
   by a starter.** Template for a studio-made role:
   (1) the country rule's Stage set, when the role's country has one;
   (2) a named template whose kind == the chosen kind;
   (3) the rest of the existing chain (dept+country → dept → country → Standard).
   Test 5 uses a country with no Stage set; test 6 asserts the country rule's
   Stage set wins even when a named template of that kind exists.
3. **Dark mode:** the studio stays light (ledger OR1). Do not attempt a dark
   studio and do not touch `pb_guided_studio` colours in P2.
4. **P1 behaviours to keep:** a draft whose request is already under way shows
   the read-only card on step 2; "Hiring team" ticks only once seen (use the
   same seen-pattern for `stages`); role page "Confirm the sign-off" button;
   board / role-page "Continue set-up" doors. All `openrole_p1` tests must pass
   unchanged.
5. **Check one P1 loose end and fix it if real:** on payobook.com, three seconds
   after confirming "Cancel this set-up" the page had not yet left the studio
   (locally it returned to Hiring). Reproduce on the local copy and on your
   server clone; if the return to Hiring can stall or fail, fix it (test + walk)
   and say so in the report; if it was only slow, record the timing.
6. **Gotchas OR1–OR8 apply** — especially OR2 (locked step refused before
   `onLeaveStep`), OR3 (stale local bundle), OR5 (`.po` blocks that exist with
   only the python flag), OR7 (headless Chrome walk), OR8 (clone = p0clone).
7. **Starters on live tenants** are laid by the module's own upgrade code only
   (R9: nothing by hand on rize / sudima). Report the per-database counts.
8. **Commit trailer:** use your own truthful model attribution, as in P1.
9. Kind labels stay the system's ("Non-tech", "Go-to-market") — P6 decides.
