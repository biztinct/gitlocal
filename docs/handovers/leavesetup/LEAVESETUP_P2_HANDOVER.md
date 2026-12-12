# LEAVESETUP P2 — the Leave set-up page (steps 1–2), adoption, the Matrix card

Fable → Opus, 12 Dec 2026. Read first, in this order: `LEAVESETUP_DESIGN.md`, `LEAVESETUP_LEDGER.md`, `LEAVESETUP_FACTS.md`,
`LEAVESETUP_P1_REPORT.md` (§6 deviations — all ten are accepted — and §8, the path API), the mock-up `docs/design/leave-setup-poc.html`
(open it in a browser and use it: it is the owner-approved reference for layout, wording and behaviour), `docs/design/GUIDED_STUDIO_STANDARD.md`.
Work only in the worktree `gitlocal-worktrees/leavesetup` (branch `leavesetup`, already on `origin/19.1`).

## 0. Scope and binding non-goals

**In scope**
1. A new screen **Leave set-up** on the shared shell (`pb_guided_studio`), five steps on the rail. Steps 1 "Kinds of leave" and
   2 "Who approves" are built in full. Steps 3 "Allowance and pay", 4 "Holidays" and 5 "Check and finish" ship in a first, honest form (§D).
2. A server facade for it (§B). One editor (LS2): after this phase the screen writes `pb.leave.path.use`, never `leave_validation_type`.
3. Adoption: a migration adopts every company whose leave route is default-equivalent; the others get a preview and a button (§C).
4. Approvals page: the Time off row becomes a summary with "Open Leave set-up" (§E). Doors: Settings step, ⌘K, the old Kinds of leave action (§F).

**Non-goals (binding)**
- No change to the engine, to `_approval_apply` / the recording seam, or to the P1 models' rules, unless a numbered test here fails because of a P1 bug —
  then fix it minimally, add a test, and list it in the report.
- Do not remove the old kinds table in Settings, do not touch the "is set up" card, no Learn lessons — those are P3.
- Do not build the Codex approval-matrix mock-up (R7). Do not add a second way to set who approves leave anywhere.
- No release, no push to `origin/19.1`, no PENDING row, no live restart. Live server read-only. Clone via `ops/claude_clone.sh` only (LS-G12), drop it after.
- Nothing by hand on rize or sudima (LS9). Never abm. Public repo: no credentials, no customer names or data in code, tests, docs or the report
  (say "rize company 1", not its name). Demo records are prefixed DEMO.
- **White-label: the word "Odoo" never appears in any string a user can see** (labels, help, errors, toasts, `.po` msgstr). Technical identifiers are untouched.
- Screen words are plain and few (concise-forms standard): one decision per step, no internal vocabulary ("route", "binding", "workflow", "adopt",
  "engine", "fast lane" never reach the screen — say "approval path", "who is asked", "approved at once").

## A. The screen

- Client action `pb_leave_setup.action_pb_leave_set_up`, tag `pb_leave_set_up`, `path` `leave-set-up`, name "Leave set-up". New files
  `pb_leave_setup/static/src/js/leave_set_up.js`, `…/xml/leave_set_up.xml`, `…/scss/leave_set_up.scss` (+ small part files if it helps), added to the manifest assets.
- Shell: `useGuidedStudio` + `GuidedStudio` exactly as `pb_leave_setup/static/src/js/policy_studio.js:30-52` does (steps, `status`, `backXmlid`, `onLeaveStep`,
  `dirty`, `?step=` deep link through `initialStep` — `guided_studio.js:19-29`). Parts from `@pb_guided_studio/js/parts` and `list_editor`; icons `gsIcon` (Lucide set, never emoji).
  Three columns per the standard: rail · the step · an aside holding progress and **Try an example**. No autosave trickery: every control saves on change through
  the facade and shows the shell's Saved state; failures toast the server's sentence.
- Steps (keys): `kinds`, `approve`, `allowance`, `holidays`, `check`. `status(key)` comes from the board's `steps` block (§B1).
- Phone width (390 px): rail folds as the shell does; the lanes board becomes a stacked list with a "Move to…" picker per kind (no drag needed). Drag is an
  enhancement on desktop only; every drag has a keyboard / button twin ("Move here"), as in the mock-up.

### A1. Step 1 — Kinds of leave
Reuse, do not rewrite: mount the existing `PbLeaveKinds` screen (`leave_setup.js:56`) inside the step in an embedded mode (prop `embedded`: its own page header and
back chip hidden — the `SettingsEmbed` / `.pbsf-embed` precedent in `pb_settings/static/src/js/settings_inplace.js:60-63`). Changes to it:
- each row gains the **approval path** as a quiet picker (the company's paths that are not for a part of the business; ready-made first, then own paths). Changing it
  calls `set_kind_path`. A kind that has exceptions shows a small "+N parts" chip that jumps to step 2 focused on that kind.
- in the kind drawer the field "Who approves it" (`leave_setup.xml:299`) becomes the same picker plus the line "Change who is on a path in step 2" (link).
  `get_kind` / `save_kind` carry `path_id` instead of `approval`; `_clean` no longer writes `leave_validation_type` (the mirror in P1 does, `leave_path.py:745`).
  For an un-adopted company the picker is the same (the mirror keeps the old route honest — DESIGN §3) — do not fork the screen by adoption state.
- "No approval" on a kind shared by several companies: the server's LS5 sentence is shown as is.

### A2. Step 2 — Who approves (the mock-up's board)
- **Lanes**: one lane per path (ready-made four in fixed order, then own paths, then "+ Add your own path"). A lane shows its steps as chips in order
  ("Their manager → HR team"), the kinds on it as cards, and for an own path its part-of-the-business tag. Move a kind by drag or "Move here".
  Dropping a kind on a path that is for a part of the business creates an **exception** (the kind keeps its main path; LS4) — the card then shows on both, the
  exception copy tagged with the part's name and an ✕ to remove it.
- **Own-path editor** (drawer): name; "For which part of the business" (Whole company | one division — label the picker with the word the Group screen uses for
  `pb.division`; read it from `pb_group`, do not invent one); 1–4 steps, each one of Their manager · Their manager's manager · Department head · HR team ·
  Payroll team · A named person (person picker + **required** stand-in picker; internal logins of this company only — the server enforces it, C7).
  Reorder with up/down buttons; delete a step; server constraint sentences are shown inline at the field. Delete a path only when nothing uses it (server refuses otherwise;
  offer "Move its N kinds to…" first). Ready-made paths open read-only with "Ready-made paths cannot be changed. Copy it to make your own." + Copy.
- **Extra checks** card (three switches, LS8 default off): "Long leave also goes to HR" + days stepper (`pb_lp_long_on/_days`); "Unpaid leave also goes to HR"
  (`pb_lp_unpaid_on`); "Ask payroll when that month's pay is already being worked out" (`pb_lp_payrun_on`). Under them the "Always true" lines from the mock-up
  (nobody approves their own leave; a missing manager goes to HR; "No approval" leave still tells payroll — LS7).
- **Seats line**: who the HR team and the Payroll team are today (names / "nobody yet") with a link "Change in People & backups"
  (the Approvals page's people tab; open it through its xmlid — find the precedent in `pb_approval_config`). A path that uses a team nobody holds shows a warning chip on the lane.
- **Not-yet-moved banner** (un-adopted company only), top of the step: one sentence on what decides leave approvals today, "See what changes", and a primary
  "Use approval paths" (§C). While un-adopted, own paths can be drafted but the lane header says "Starts working when you switch to approval paths".

### A3. Aside — Try an example
Pickers: kind, person (employee search), days, first day (defaults: first kind, the reader, 1, today). Answer = the ordered list of who would be asked, by name,
with the reason for every dropped or added step ("No manager on the employee record, so HR is asked", "Over 10 days, so HR is also asked", "Approved at once.
Payroll is told because March pay is being worked out"). Purely a read (`try_example`) — creates nothing.

## B. Server facade — `pb.leave.setup` (extend `pb_leave_setup/models/leave_setup.py`; put the new methods in a new file `models/leave_set_up.py` with `_inherit`)

Gates: reads `_can_read` (:67), writes `_can_write` (:73); `adopt_paths` / `unadopt` additionally need the Time off administrator group or settings admin.
Everything is for `self.env.company`; never trust a company id from the client. Methods are public (RPC) and return plain dicts; errors are `UserError` sentences.

1. `get_set_up()` → `{company, adopted, can_write, can_adopt, steps:{key:{state,line}}, paths:[{id,name,ready_key,own,division:{id,name}|False,
   steps:[{id,kind,label,user,standin}], kinds:[ids], exceptions:[{use_id,kind_id}], warn:[sentences]}], kinds:[{id,name,active,main_path_id,
   exceptions:[{use_id,division,path_id}], shared:bool}], divisions:[{id,name}], division_word, extras:{long_on,long_days,unpaid_on,payrun_on},
   seats:{hr:[names], payroll:[names]}, legacy:{state:'default'|'custom'|'off'|'none', lines:[plain sentences describing today's route]}, checks:[…§D]}`.
   Calls `_lp_ensure_company()` first (idempotent). One call paints the page; keep it under ~25 queries for 80 kinds (prefetch; no per-kind search).
2. `set_kind_path(kind_id, path_id, division_id=False)` — main row when the path has no division, else create/replace the exception for that division.
   `remove_exception(use_id)`.
3. `save_path(path_id, vals)` (`0` = new; vals `name, division_id, steps:[{id?,kind,user_id?,standin_user_id?}]` in order) → the path dict; `copy_path(path_id)`;
   `delete_path(path_id, move_to=False)`.
4. `set_extras(vals)` — the four company fields only.
5. `try_example(kind_id, employee_id, days, date_from)` → `{path:{id,name,exception:bool}, asked:[{who, names:[…], why}], notes:[…], at_once:bool, tell_payroll:bool}`.
   Build it from `effective_path`, `_lp_step_status`, `_lp_facts` on an **unsaved** `hr.leave.new({...})` (never create) and `_approval_slot_uids`; for the pay-month
   and unpaid facts call the same helpers the adapter uses (do not re-implement them). For an un-adopted company answer from the same path data and add the note
   "This starts working when you switch to approval paths."
6. `search_people(term, limit=8)` — internal active users of the company (id, name, job). `search_employees(term)` for the example.
7. `adoption_preview()` → `{state, today:[sentences], after:[sentences], changes:[sentences], pending:int}`; `adopt_paths()` → `get_set_up()`; `unadopt()` (admin only, no button
   in P2 — it is the rollback door, exercised by a test).

## C. Adoption

- **Automatic** — migration `pb_leave_setup/migrations/<new version>/post-10_adopt_default.py` (+ the same call from `post_init_hook` and the
  `pb_approval_config` `end-` relay if seeding needs it — AM70/75/91/150; read how P1's `post-10_leave_paths.py` does it): for every company,
  `_lp_ensure_company()`; if `not pb_lp_adopted and _lp_legacy_is_default()` → `_lp_adopt()` inside a savepoint; log one line per company
  (adopted / left: reason). A failure for one company is logged and leaves that company un-adopted; it never fails the upgrade.
  Expected live outcome (P1 report §4): adopted = payobook companies 1, 2, 6; payobook_template 1; p0clone 1; rize 377. Left = payobook 5, payobook 7, rize 1, sudima 1.
- **Requests already waiting** keep the route they started on; prove it (test 14). `_lp_adopt` must not touch open requests.
- **By hand** ("Use approval paths", un-adopted companies): `adoption_preview()` drives a confirm panel: "Today" (what the old route does, in sentences — for a
  route with a step that can never apply say plainly "Nobody is asked: the step's rule can never be true"), "After" (each kind → its path, grouped by path with counts),
  "What changes" and "N requests already waiting finish the old way". Confirm → `adopt_paths()`. After adoption the old route stays in the Approvals list
  history but is unbound for leave (what `_lp_adopt` does today — check, do not re-design), and the Approvals row shows §E.
- Before `_lp_adopt` on a company whose paths need a team nobody holds (`hr_lead` / `payroll_mgr`), the preview lists it as a warning; it does not block.

## D. Steps 3–5 in P2 (first form; P3 deepens them)

- 3 "Allowance and pay": a summary card — kinds with no pay answer (count, opens step 1 filtered), the leave policies in use (names, opens
  `pb_leave_setup.action_pb_leave_policies`). 4 "Holidays": summary card — countries with a holiday calendar and the next three holidays; door to the existing
  Holidays screen (find its xmlid in `pb_timeoff`; open by xmlid, R180). No editing in these two steps yet; each says one line of what it is for.
- 5 "Check and finish": the `checks` list, each `{key, level:'fix'|'look', line, fix:{label, call, args}|None, go:{step, focus}|None}`. P2 checks:
  not yet on approval paths (go → step 2 banner); a path names a team nobody holds; a named person or stand-in who has left / cannot sign in; a path for a part of the
  business that has no people; an own path used by no kind (look); a kind with exceptions whose main path is "No approval" (look — LS5 means the exception cannot hold; server
  already refuses, show any legacy case); kinds with no pay answer (go → step 1). One-press fixes only where the fix is unambiguous (e.g. "Remove the exception").
  A green "Leave is set up" state when no `fix` remains.

## E. Approvals page (`pb_approval_config`)

- Adopted company: the Time off row in the Matrix (`matrix_facade.py` row builder; P1 hid managed bindings at :225-300 and :2009-2104) shows one summary line
  ("Set on Leave set-up · 3 approval paths in use") and one button **Open Leave set-up** (xmlid door, `?step=approve`); no builder, no "Create a workflow" for the leave
  process, the P1 refusal sentence stays behind it. Un-adopted company: the row is as today **plus** a quiet link "Kinds of leave and approval paths" to the same page.
- The builder's condition control defect (FACTS §1.3) for the leave route of an un-adopted company: show an `in […]` condition read-only as
  "only when the kind of leave says so" and do not let the picker rewrite it into a bool (smallest possible change; test 19). No other builder change.

## F. Doors

- `pb_leave_setup.action_pb_leave_kinds` (old Kinds of leave action): keep the xmlid, point it at the new screen on step `kinds` (every existing door keeps working:
  Settings "More options" at `settings_inplace.js:98-99`, the two ⌘K rows `leave_setup_palette.js:49-70`, `pb_leave_open` lens → still opens the ready-made kinds panel).
- New ⌘K row "Leave set-up" (seq 3825) and "Who approves leave" (→ `?step=approve`, seq 3826), same gate list. Rename the settings category card label to "Leave set-up"
  (`leave_setup_palette.js:31-45`); a test in this module pins the spelling shared with pb_settings — keep it passing.
- Leave policies home and studio: a "Leave set-up" back door where they show a back chip today (no layout change).

## G. Numbered tests (new file `pb_leave_setup/tests/test_leavesetup_p2.py` unless noted; `post_install`, P1's fixtures in `test_leavesetup_p1.py`)

1. `get_set_up` shape for a seeded company; reader without `_can_read` is refused; query count bound.
2. `set_kind_path` main row → mirror writes `leave_validation_type`; officer without `_can_write` refused.
3. `set_kind_path` with a division path creates an exception, main row untouched; second call replaces; `remove_exception`.
4. LS5: "No approval" on a kind shared by two companies → the server sentence; nothing written.
5. `save_path` new own path (manager → named person + stand-in); person without stand-in refused with the field named; >4 steps refused; ready-made refused.
6. `copy_path` of a ready-made gives an editable own path with the same steps; `delete_path` in use refused; with `move_to` moves the kinds then deletes.
7. `set_extras` writes only the four fields (an extra key is ignored or refused, never written).
8. `try_example` creates no `hr.leave`, no request (counts before = after) and no chatter.
9. `try_example`: manager present → manager, then HR on "Manager, then HR"; no manager → HR with the reason; asker is their own manager → dropped with the reason.
10. `try_example`: long-leave switch on, days over the limit → HR added with the reason; switch off → not added.
11. `try_example`: "No approval" kind in a month with a pay run being worked out → `at_once` and `tell_payroll`.
12. `try_example`: named person away today → stand-in named, with the reason; exception path used for an employee in that division, main path for others.
13. Migration function on a default-equivalent company adopts it (bindings exist, `pb_lp_adopted`), on a customised one leaves it and logs why; running twice changes nothing.
14. A request submitted before adoption finishes on its old route after adoption; a request after adoption runs the path's route.
15. `adoption_preview` for a route whose only step can never apply says nobody is asked; `adopt_paths` by an officer without the admin right refused; by an admin adopts; `unadopt` restores the old binding.
16. Adopted company end to end through the facade only: set an own path (manager → payroll) on a kind, submit a leave as an employee, manager approves, payroll approves,
    leave is `validate` and the approvers are recorded (P1 seam) — no direct model writes in the test.
17. `pb_approval_config`: adopted company's Time off row carries the summary + door and no builder action; un-adopted row carries the link (`tests/test_leavesetup_managed.py`).
18. Old action xmlid opens the new tag; palette rows and the settings card exist with the gate list (static test, the existing spelling test still passes).
19. Builder: an `in […]` condition on a leave step survives open → save draft unchanged (facade-level test; static test for the read-only wording).
20. Static: no user-visible string in the new JS/XML/PY contains "Odoo", "workflow", "binding", "route", "adopt"; every new string has vi_VN and id_ID entries
    (and is in `pb_leave_setup.pot` / `pb_approval_config.pot`), appended as text with the three comment lines (FACTS §5).
21. `checks`: each P2 check appears for a fixture that triggers it and disappears after its fix call.

## H. Verify, then report

1. Local: baseline BY NAME vs after for `biz_approval_workflow,pb_approval_config,pb_timeoff,pb_leave_setup,pb_me_team,pb_settings` (FACTS §5 command; LS-G1, LS-G10).
2. Upgrade-only run on a fresh local copy: 0 errors; state which companies the migration adopted.
3. Clone (`ops/claude_clone.sh up …`, LS-G12): upgrade 0 errors; adoption line for p0clone company 1 = adopted. **Browser walk on the clone through the tunnel,
   signed in as an HR administrator, at 1440 px and 390 px, console clean** (browser validation is mandatory before a screen is called done): open Leave set-up from
   Settings and from ⌘K; change a kind's path on the row and in the drawer; build an own path with a named person + stand-in for one part of the business; move a kind
   onto it (exception appears); flip each extra switch; run three examples; open Approvals and use "Open Leave set-up"; then as an employee request leave on that kind
   and approve it down the path. Compare against the mock-up side by side and list every visual difference you left in. Save screenshots outside the repo. Drop the clone.
4. Self-review against this handover section by section; simplify pass on the new JS (no dead code, no second copy of a helper that `pb_guided_studio` already has).
5. Bump every touched manifest; feature-scoped commits on `leavesetup` ending with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; do not push.
6. Report `docs/handovers/leavesetup/LEAVESETUP_P2_REPORT.md`: tests table (1–21), baseline by name, upgrade + clone proof, the browser walk result with the
   list of differences from the mock-up, deviations (each with why), anything P3 needs, new gotchas appended to the ledger (LS-G13…).
   Stop and report rather than improvise if the architecture in DESIGN §3 does not hold somewhere.
