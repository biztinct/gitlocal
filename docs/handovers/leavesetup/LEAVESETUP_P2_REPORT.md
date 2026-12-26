# LEAVESETUP P2 — report (Opus, 12 Dec 2026)

Branch `leavesetup` (worktree `gitlocal-worktrees/leavesetup`), rebased on `origin/19.1` `6ab7bd46c`.
**Not pushed, not released, no PENDING row, nothing restarted on the live server.**

| Commit | What |
|---|---|
| `61ca0770c` | Approvals page: the Time off row's summary + door, refusals behind it, `in [...]` condition read-only in the builder; tests 17, 19 (pb_approval_config 19.0.1.16.0) |
| `1c1cfd609` | `pb.leave.setup` facade (`models/leave_set_up.py`), `_clean` no longer writes `leave_validation_type`, migration 19.0.1.5.0 + install hook adoption, tests 1–16, 18, 20, 21; P1 fixture made a shared base; pb_me_team P8 test pinned to the legacy route (pb_leave_setup 19.0.1.5.0, pb_me_team 19.0.1.2.5) |
| `84e7d5871` | the screen (`leave_set_up.js`, `leave_set_up_board.js`, `.xml`, `.scss`), Kinds of leave embedded, doors (old xmlid, ⌘K ×2, Settings card, Leave policies back chip), vi/id |
| `59f7dfe25` | fix found on the clone walk: no `parseInt` inside a template (drawer pickers threw) |
| (this commit) | report + ledger LS-G14…LS-G21 |

## 1. Tests 1–21

All run on the local runtime (FACTS §5 command), copies of `sf_t2_base`.

| # | Test | Where | Result |
|---|---|---|---|
| 1 | `get_set_up` shape; non-reader refused; query count flat in the number of kinds (+20 kinds ≤ +2 queries, ≤ 60) | `pb_leave_setup/tests/test_leavesetup_p2.py::test_01` | pass |
| 2 | row write → mirror; officer refused | `::test_02` | pass |
| 3 | division path → exception, main untouched; second call replaces; `remove_exception` | `::test_03` | pass |
| 4 | LS5 sentence on a shared kind, nothing written; a company-only kind may be "No approval" | `::test_04` | pass |
| 5 | own path manager → named + stand-in; no stand-in → `step:1:standin_user_id`; 5 steps → `steps`; same people as a ready-made → `steps`; same name → `name`; ready-made refused | `::test_05` | pass |
| 6 | `copy_path` draft of a ready-made (same steps, unsaved — see §5.2), saved changed; `delete_path` in use refused; with `move_to` moves then deletes | `::test_06` | pass |
| 7 | `set_extras` writes the four fields only (extra keys ignored), 0 days refused, officer refused | `::test_07` | pass |
| 8 | `try_example` creates no leave, request, message or activity | `::test_08` | pass |
| 9 | manager then HR; no manager → dropped with the reason + HR; asker is own leave manager → dropped "is the one asking" + HR added | `::test_09` | pass |
| 10 | long-leave switch on, 12 > 10 → HR added "Over 10 days…"; 3 days / switch off → not | `::test_10` | pass |
| 11 | "No approval" kind: `at_once`; month being paid → `tell_payroll` + note | `::test_11` | pass |
| 12 | named person away today → stand-in named with the reason; division exception for a person in it, main path for others | `::test_12` | pass |
| 13 | `_lp_auto_adopt` adopts the seeded route, leaves a customised one with "customised leave route" in the log; twice → nothing new | `::test_13` | pass |
| 14 | a request made before adoption finishes on the old route; a new one runs the path's route | `::test_14` | pass |
| 15 | route whose only step can never apply → "nobody is asked … can never be true" + "So every request is approved at once today."; HR manager and officer refused; admin adopts; `unadopt` restores | `::test_15` | pass |
| 16 | end to end through the facade only: adopt, own path manager → payroll, kind made by `save_kind` with the path, leave by the employee, manager then payroll approve → `validate`, request `applied`, both decisions recorded | `::test_16` | pass (see §5.4) |
| 17 | Time off row: adopted → summary + door + no builder (`workflow_id` 0, `bulk` managed), create / place-route refused with the P1 sentence; un-adopted → row as today + link | `pb_approval_config/tests/test_leavesetup_managed.py::test_17` | pass |
| 18 | old xmlid → tag `pb_leave_set_up` + `pb_ls_step: kinds`; new action path; palette rows 3825/3826 with `LEAVE_SETUP_GATE`; Settings card "Leave set-up"; Leave policies back door | `::test_18` | pass |
| 19 | builder: `in [...]` condition survives open → save draft twice; static read-only wording | `test_leavesetup_managed.py::test_19` | pass |
| 20 | no "Odoo / workflow / binding / route / adopt" in any new visible string (JS `_t`, template text and HTML attributes, Python `_`); every one in `.pot`, vi_VN, id_ID (+ the 7 Matrix words) | `::test_20` | pass |
| 21 | each check appears for a fixture and goes after its fix: not adopted, team nobody holds, named person left, empty part, unused own path (one-press `delete_path`), exception under "No approval" (one-press `remove_exception`), no pay answer | `::test_21` | pass |

Changed on purpose: `TestSetup.test_s2_tenant_staff_reach_it` now expects the old xmlid's tag `pb_leave_set_up`;
`TestP8StuckLeave.test_t7…` (pb_me_team) unadopts its company first (§5.5).

## 2. Baseline compared BY NAME (H1)

Before = `fabe63319` (P1 + handover) as a full detached worktree (not a `git archive`, so no LS-G10 layout effects), on
`ls_p2_before`; after = `59f7dfe25`-equivalent code on `ls_p2_final`, both `-u` the six modules with the six `--test-tags`.

| module | before | after |
|---|---|---|
| biz_approval_workflow | 124 | 124 |
| pb_approval_config | 242 | 244 |
| pb_leave_setup | 130 | 151 |
| pb_me_team | 31 | 31 |
| pb_settings | 313 | 313 |
| pb_timeoff | 307 | 307 |
| **total** | **887** (14 failed + 10 errors) | **908** (14 failed + 10 errors) |

**The 24 failing names are identical before and after** (`comm` of the two sorted lists is empty both ways):
TestLeaveRules ×6, TestTimeoff.test_03/05, TestHolidaysFacade ×2, TestInboxFacade.test_u10_an_arranged_exception…,
TestApprovalStaticContract.test_the_look_invents_no_colour…, TestTidy3Vietnamese (pb_approval_config subtest),
TestMyTeamPages.test_mt6/mt6b, TestP7Vietnamese.test_z06d/z06e, TestP8bStatic.test_t3…, TestP8cStatic.test_t1_t5…,
TestPortalHttp.test_p4_the_page, TestSeed.test_u12…, TestStarters.test_r2…, TestStepWords.test_t4…,
TestVietnameseIsComplete.test_u13…, and the carry-log duplicate-key error line of TestLeaveRules. No new failure.
The intermediate run found one (TestP8StuckLeave.test_t7, §5.5); fixed before the final run. After the template fix
(`59f7dfe25`) `pb_leave_setup` alone was run again: 125 post-install tests, only TestPortalHttp.test_p4 and
TestStarters.test_r2 fail (both baseline names).

## 3. Upgrade proof (H2) and clone (H3)

**H2, local, upgrade only** — copy of the P1-level database (`ls_p2_before`, i.e. what the five live databases are now),
`-u pb_approval_config,pb_leave_setup,pb_me_team`: exit 0, **0 ERROR / CRITICAL lines**; versions 19.0.1.16.0 / 19.0.1.5.0 /
19.0.1.2.5; migration log: company 542 adopted, company 1 adopted, "2 compan(ies) adopted, 0 left"; 6 `lp:` bindings, 6
managed routes (3 per company). (A first try on a plain `sf_t2_base` copy with only those three modules showed
`pb.grouping has no table` errors: that base predates P1/GROUPINGS and `pb_group` is not upgraded unless a module it depends
on is — an artefact of the base, not of P2.)

**H3, server clone** (`ops/claude_clone.sh up pb_approval_config,pb_leave_setup,pb_me_team`, copy of p0clone, which already
had P1 from this morning's release). Brought up three times: the first `up` collided with another session's `up` (LS-G21), the
second ran at `59f7dfe25` but the 08:52 live release (another session's) killed the clone service; the third ran at `59f7dfe25`
and was used for the walk. Every staging: upgrade unit exit 0, **0 ERROR / CRITICAL lines** in `upgrade.log`; versions
pb_leave_setup 19.0.1.5.0, pb_approval_config 19.0.1.16.0, pb_me_team 19.0.1.2.5; migration log
"company 1 (My Company) adopted … 1 compan(ies) adopted, 0 left" — **p0clone company 1 = adopted**; 3 active `lp:` bindings.
Walk fixtures on the clone only (logged as NOTE lines): five DEMO logins, a DEMO department and the division "DEMO Walk North".
Clone dropped at 09:07 UTC (service inactive, database gone, `/tmp/claude-clone` removed); START/DONE/NOTE lines are in
`/opt/deploy-notes.md`.

**Which companies were adopted** — local (both bases): companies 1 and 542 (all there are). Clone: company 1.
Expected live outcome (P1 §4, not run here): payobook 1, 2, 6; payobook_template 1; p0clone 1; rize 377 adopted;
payobook 5, payobook 7, rize 1, sudima 1 left.

## 4. Browser walk

Signed in on the clone (through the tunnel) as a DEMO HR administrator (Time off administrator + HR manager + approvals admin).
Interactive walk in Chrome (window 1920 px wide — this Chrome window cannot be narrowed, LS-G18), then the same pages in a headless
Chrome at **1440 px** and **390 px** (screenshots below). **Console clean** in both: no error or exception after the fix; the only
headless messages are "Worker service failed to initialize" warnings that the headless shell prints for every page (no shared
worker there).

| Walk step | Result |
|---|---|
| Open from Settings | The Settings door is the old Kinds of leave xmlid (Settings "More options" and the Settings card): it opened Leave set-up on step 1. On p0clone this login's Settings index has no Workforce leave entry to click, so the door was opened by its xmlid. |
| Open from ⌘K | "Leave set-up" and "Who approves leave" rows both listed; "Who approves leave" opened step 2. |
| Change a kind's path on the row | Sick Time Off → "Manager, then HR": saved, rail "3 paths in use". |
| …and in the drawer | Compensatory Days → "HR only", Save: saved. **This is where the `parseInt` defect showed** (first staging: `v10 is not a function`, Save stayed off); fixed in `59f7dfe25`, re-staged, re-walked: saved. "Change who is on a path in step 2" link → step 2 with that kind picked. |
| Own path, named person + stand-in, one part of the business | "DEMO North: manager, then a named person" for DEMO Walk North: their manager → DEMO Walk Named (stand-in DEMO Walk Standin). Saved, lane shows "DEMO Walk North only · Yours". |
| Move a kind onto it (exception) | Sick Time Off picked → "Use for DEMO Walk North": the card shows on the division lane (amber, ✕) and on its main lane as "except DEMO Walk North". Drag also checked: Extra Hours dropped on "HR only" (HTML5 drag events; a synthetic mouse drag does not fire them). |
| Flip each extra switch | Long leave on (days 3), unpaid on, payroll on, then unpaid and payroll off again: each showed "Saved". |
| Three examples | Staff · Sick Time Off · 1 day → "1 DEMO Walk Boss (Their manager), 2 DEMO Walk Named" + "Works in DEMO Walk North, so the … path is used"; Staff · Paid Time Off · 5 days → boss, then the HR team; Admin · Extra Time Off → "Approved at once. Nobody is asked." |
| Approvals → Open Leave set-up | Leave row: "Set on Leave set-up · 4 approval paths in use" + Open Leave set-up, no version, no "Where this applies"; the button opened step 2. |
| Employee requests, approved down the path | As DEMO Walk Staff, `pb.ess.workforce.apply_leave` (the employee page's own call) for Sick Time Off on 21 Dec → `confirm`; DEMO Walk Boss `action_approve` → still `confirm`; DEMO Walk Named (no time-off rights) `action_approve` → **`validate`**, first approver Boss, second approver Named; the request ran `lp:5` (the division path), state `applied`, both steps done. These three were JSON-RPC calls in each person's signed-in browser session, not clicks on the employee pages. |

Screenshots (outside the repo): `/private/tmp/claude-502/-Users-adity-Documents-GitHub-gitlocal/c3fc7465-0327-4923-bd27-37f13e2e4ea5/scratchpad/shots_clone1440/`
and `…/shots_clone390/` (kinds, approve, lanes, editor, example, allowance, holidays, check, matrix), local ones in `…/shots_local390/`.

**Visual differences from the mock-up left in**
1. Top bar is the shell's ("Saved · 3 of 5 steps done · Skip to the end"), not the mock's "Saved as you go" pill; the rail has
   Required / Optional / Finish groups and no "This replaces four places" note.
2. Step 1 is the existing Kinds of leave screen embedded (step strip, tabs, Filters, Country / Allowance / Status columns, its own
   drawer with five numbered sections); the mock's compact table with country chips, pay dot and an on/off switch column was not
   rebuilt (handover A1: reuse, do not rewrite). The path is a select on the row and in the drawer (mock: radio list with chains).
3. The aside: "Leave set-up so far" card first, then the dark "Try it · Who is asked" card (standard §2.4). The mock had a white
   example card with a "Nothing is sent" pill, a "Pay being worked out yes/no" input (here: a first-day date; the server checks the
   real pay runs) and a "Where this shows" card (not built).
4. Path editor is the shell's side panel (beside the lanes at ≥1240 px, a sheet on phones), part of the business is a select, steps
   reorder with up/down; mock: inline card, pick buttons, a ← arrow.
5. Lanes carry "N kinds" and View/Edit; while the editor is open at ≥1240 px the lanes go to one column; a long kind name with
   "except …" wraps inside its card.
6. Always true: four lines (adds LS7's payroll line, drops "No answer in 2 working days").
7. Step 3: two number cards + the policy list (mock: three cards and per-country policy rows with "Start one"); step 4: country
   chips + next three holidays (clone has no holidays, so only "United States"); step 5: one line + "Needs fixing" per check, with
   Show me / one-press fix (mock had a second explanatory line and more fix kinds).
8. On phones the app's own sidebar stays as an icon column, so the page is ~330 px wide inside 390.

## 5. Deviations (each with why) and things for Fable

1. **LS5 refusal is one-way.** `set_kind_path` refuses "No approval" on a shared kind when any other company's main path is
   not "No approval" (the handover's sentence, nothing written). Moving a shared kind OFF "No approval" is still allowed and,
   through P1's mirror, puts the other companies' main rows on "HR only" (P1 test 11 behaviour). Decision for Fable: should that
   direction also be refused? On payobook (5 companies) most "No approval" kinds are shared, so refusing it would make them
   uneditable from this page.
2. **`copy_path` returns an unsaved draft**, not a saved copy: P1's C5 refuses an own path that asks the same people as another
   path (a copy of a ready-made path always does). The editor opens the draft named "Copy of …"; it saves once changed.
3. **`save_path` answers `{ok: false, field, message}`** for refusals instead of raising, so the editor can put the sentence at the
   field (`name`, `division_id`, `steps`, `step:<n>:user_id`, `step:<n>:standin_user_id`). Access refusals still raise.
4. **Test 16's "approvers are recorded"** is proven on the approval request (both approved seats) and the leave's tracking message
   (authored by the last approver). `first_approver_id` is empty there: an own path mirrors `hr` (single validation), so stock
   records only the last approver, and the payroll login has no employee record (LS-G17). The recording seam was not touched.
5. **pb_me_team's P8 stuck-leave test** now unadopts its company first. After adoption, a request whose manager cannot hold a seat
   goes to the HR team instead of stopping (DESIGN §3, P1 deviation 5) — the story the test tells is the legacy route's.
   Worth knowing for live: on adopted companies a portal manager who is not yet a supervisor no longer holds the request; HR does.
6. **Query count ~50, not ~25** for `get_set_up` (flat in the number of kinds): home-country rule ~9, the old route through P1's
   API ~10, the two teams ~7, rest ~24. Seeding runs only when something is missing (LS-G19). Test 1 pins "flat" and ≤ 60.
7. **People & backups door is read when pressed** (`get_people_action`), not built into `get_set_up` (saved 5 queries);
   `get_set_up` carries `people_door: bool` instead of an action.
8. **Extra keys** in `get_set_up`: `step_kinds` (labels for the editor's add buttons), `allowance` (step 3), `people_door`;
   `get_holidays()` is a separate call made when step 4 opens. `try_example` also returns `who`, `employee_id`, `kind` and a
   `state` per row (`asked` / `added` / `dropped`).
9. **The own-path editor is the shell's side panel (`GsRowPanel`, wide)** as the handover says (drawer), not the mock-up's inline
   card above the lanes.
10. **Leave policies studio keeps its back chip** ("Back to Leave policies"); only the Leave policies list's chip became
    "Leave set-up" (adding a second chip to the studio would change its layout; its back chip already returns to Leave set-up when
    opened from there, through the breadcrumb).
11. **No `end-` relay** in pb_approval_config for adoption: on all five live databases every module is installed and the `post-`
    migration covers the upgrade; the install hook covers a fresh database. A company created after P2 is NOT adopted
    automatically (it shows "not on approval paths yet" and the banner) — P3 may want `res.company.create` to adopt when the seeded
    route is laid.
12. **Always-true card**: three lines from the mock-up plus LS7's "Leave with no approval still tells payroll"; the mock-up's
    "No answer in 2 working days → HR told" is left out (it depends on each route's late-step safeguard, not verified here).
13. Drive-by fix: the kind drawer's **Company** picker had the same `parseInt`-in-template defect (pre-existing); fixed with the
    path picker (`onId`).

## 6. What P3 needs

- Steps 3–5 are first forms: step 3 and 4 are read-only summaries with doors; Check and finish has one-press fixes only for
  "remove the exception" and "remove an unused path".
- The old kinds table in Settings (`INPLACE["leave_kinds/leave_kinds"]`) still exists; its "More options" now opens Leave set-up.
- New companies are not adopted automatically (§5.11). `unadopt` has no button (rollback door only).
- §5.1 decision (shared kinds leaving "No approval").

## 7. New gotchas

Appended to `LEAVESETUP_LEDGER.md`: LS-G14 … LS-G21.

## 8. Self-review and simplify pass (H4)

Section by section against the handover: A (screen, shell use, steps, phone layout, drag + button twin, A1–A3), B (all seven
facade groups), C (migration + hook + preview + by-hand switch, waiting requests untouched — test 14), D (steps 3–5 first form,
the P2 check list, green state), E (row summary + door, link for the others, builder read-only `in`), F (old xmlid, two palette
rows, Settings card, Leave policies back door) — all built; deviations are §5. Simplify: removed a dead getter and an unused
constant / import found in review; the page uses the shell's parts (`GuidedStudio`, `GsRowPanel`, `GsSwitchRow`, `GsField`,
`GsExample`, `GsChecklist`, `gsIcon`) and adds only `LsPersonSearch` (the shell has no person picker). No second copy of a shell
helper. Public-repo check: no credential, customer name or customer data in code, tests, docs or this report (the walk password
lives only in the scratchpad; fixtures are DEMO-prefixed).
