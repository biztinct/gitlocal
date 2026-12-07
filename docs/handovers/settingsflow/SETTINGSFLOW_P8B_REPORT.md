# SETTINGSFLOW P8b — report ("everything in place", part 3b: the twelve builders that needed an inside-Settings mode)

Built from `SETTINGSFLOW_P8_HANDOVER.md` §0, §1, the P8b row of §2 and the P8b parts of §3–§6, in worktree
`gitlocal-worktrees/settingsflow` (branch `settingsflow`). Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF73–SF78).
All twelve builders of the P8b row are done; nothing of P8b is left for a continuation.

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `f6ce9ee70` | deployment log: P8b in preparation |
| `07917624f` | SETTINGSFLOW P8b: twelve builders in place, tabs for several-screen steps (+ ledger SF73–SF78) |
| `bb0446a87` | the screens' own button look given back inside Settings (SF79) + two test regexes corrected |
| `6967d1f20` | the P8b test reads multi-line selectors |
| `471653ce3` | deployment log: P8b ready — **released** (module trees = `6967d1f20`) |
| this commit | this report, deployment log (released) |

## 2. Tests (local, `~/odoo19`)

Same command both sides: `-u <the 14 modules> --test-enable --test-tags /pb_settings,/pb_formula_studio,/pb_approval_config,/pb_integrations,/pb_doc_studio,/pb_statutory,/pb_pay_delivery,/pb_group,/pb_hiring,/pb_review_forms,/pb_form_studio,/pb_form_studio_portal,/pb_blueprint,/pb_tenants`
on copies of `sf_p8b_base` (= `sf_p7a_base` + `pb_review_forms`, `pb_tenants`). Before = `f6ce9ee70`'s fourteen modules
(`git archive`) in a folder ahead of the worktree (`sf_p8b_tb`); after = this branch in the real layout (`sf_p8b_tr`).

| Run | Before | After |
|---|---|---|
| result line | 2,461 run — 48 failed, 18 errors | 2,470 run — 50 failed, 9 errors (first run) |
| pb_settings alone on the final code | — | **0 failed, 0 errors** (after the selector-reading fix, the P8a/P8b static and reader classes again: 0 failed) |

**Failing-name diff.** Only after, in the first run: `TestP8aStatic.test_t3` and `TestP8bStatic.test_t1` — two
regexes of this phase's own tests (a nested media query, a tab label on its own line), corrected in `bb0446a87` and
green on the rerun; and `pb_approval_config TestP7Vietnamese.test_z06e` — it reads OTHER modules' catalogues
(`pb_comp_ben`, `pb_lifecycle`: placeholders lost in their Vietnamese), which the frozen "before" folder cannot reach
(its sibling `test_z06c` fails there for the same reason); no file it reads was touched here. Only before (10 names):
the usual frozen-folder artefacts (icon-registry and sibling-folder walks in pb_approval_config, pb_group, pb_hiring,
pb_settings, pb_statutory). The ~48 names failing on both sides were failing before (local data, no outgoing mail, no
Google; e.g. `pb_statutory TestFormulaStudioBackChip.test_hub_back_returns_nothing_without_a_back_door`,
`pb_integrations TestLedgers.test_the_ledgers_never_sudo`). **No new failing name.**

| # | Test | Where | Result |
|---|---|---|---|
| T1 | static (`test_settings_p8b`): every step is `{kind: "builder", embed}` or `{kind: "tabs"}` with the right cards, every finder names its client action, nothing imported; every element hidden inside Settings is still in its template behind `!props.inSettings` only (17 guarded elements in 13 modules). **Run time**, before code (port 8070) vs this branch (8069), same database, each screen opened as a normal client action: the header's outerHTML hashes identical for Approval Matrix, Integrations, Mapping, Documents, Insurance & Tax, Bank layouts, Group, Application forms, Review forms, Field library, My Payobook page, Guided setup and Tenants; page names and addresses identical. Formula Studio's own files are unchanged in this phase | test + walk | pass |
| T2 | static: none of the screens writes `router.pushState` / `replaceState` / `updateActionState`; the guided setup's `_rememberInUrl` returns on `inSettings` before its `router.pushState`; Mapping's `_publishPlace` returns on `inSettings`. **Run time**: a spy on `history.pushState` / `replaceState` and on the page title while opening every P8b step and tab (11 on the main page, 5 on the menu pages) and while saving inside six of them: **0 calls**, address and title unchanged — including the guided setup creating a draft (on its own screen that writes `?config_id=`) | test + walk | pass |
| T3 | static: `BUILDER_KINDS = ["builder", "tabs"]`, leaving a tabs step re-reads its facts (SF64), the tall frame and the page-builder rules are all scoped to `.pbsf-embed--…`, no `:has(`, no bare `min(` (SF14). Walk: see W2 | test + walk | pass |
| T4 | a plain user: `pb.hiring.get_forms` → AccessError ("Application forms are for the hiring team."), `pb.bank.layout.studio.set_other_name_policy` → AccessError. Every P8b step is only offered behind its category's own gate (unchanged); a screen whose card carries a padlock is never mounted (the step falls back to facts + its padlock row, P8b); a tab whose screen refuses the reader leaves the tab row; a screen that throws is caught by P8a's `onError` (SF70) | test + code | pass |
| T5 | (P8c) | — | — |
| T6 | `pb_guided_studio` not changed at all (static: no `pbsf`, `builder`, `pinned`, `tabbed` in the shell's files); its version stays 19.0.1.9.0 | test | pass |
| T7 | one new word, "Field library" (vi "Thư viện trường dữ liệu"), in `pb_settings.pot` AND `vi_VN.po` with `#. odoo-javascript`; no other module got a new user-visible word; none says "Odoo". `PoFileReader` parse clean (1,049 entries each). The Vietnamese for "Tenants" in pb_settings was "Người thuê nhà" (a house renter) and is now "Đơn vị thuê bao", the step's own word | test + parse script | pass |

Earlier tests amended (listed, not hidden): `TestInPlaceStatic.test_t10` (INPLACE count 45 → 59), `test_settings_lists
.test_p7a_steps_and_kept_buttons` (Group's and Companies' lists are now tabs: same list specs), `TestP8aStatic.test_t2`
(the builder line now skips a padlocked card), `TestP8aStatic.test_t3` (`BUILDER_KINDS`/`WIDE_KINDS` gained "tabs"; the
slim-list media check reads only the two slim-list queries).

## 3. What each builder shows inside Settings

| Step (page) | The screen | Hidden inside Settings | Still shows | Module changed |
|---|---|---|---|---|
| Formula Engine (main) | `pb_formula_studio`, in a window-high frame | its back chip (empty trail, P7b) | everything: the configuration list pop-up on arrival (as on its own screen, SF74), the studio bar, Build / Validate / Compare / Health, the component panes | no (styles in pb_settings) |
| Approvals (main) | `pb_approval_matrix` | the hero's eyebrow, title and line ("Approval Matrix"); the empty hero card around the actions (pb_settings style) | "Bring in from a spreadsheet", "Create a workflow", Matrix / People & backups / History, the route builder | pb_approval_config 19.0.1.10.6 |
| Integrations › Integrations (main, tab) | `pb_integrations` | the title, line and back chip | "Connect a system", the numbers, time clocks, connectors / data | pb_integrations 19.0.1.16.1 |
| Integrations › Mapping (main, tab) | `pb_mapping_studio`, in a window-high frame | the "Mapping" wordmark (the tab says it); it does not publish its place to the helper (Settings keeps it) | Application sources, the scheme picker, Connections / Transformations / Journey / Tools | pb_formula_studio 19.0.1.218.4 |
| Documents (People) | `pb_doc_studio` | the back chip row, the hero's icon, title and line; the hero card (pb_settings style) | "New document", the gallery; the letter designer in a window-high frame | pb_doc_studio 19.0.1.5.1 |
| Insurance & Tax (Payroll) | `pb_statutory` | the title, line and back chip | Contribution analysis, Tax table, Insurance policy, tax country, the numbers and ledgers. A policy started here comes back to the step (was: the Statutory screen on its own, SF77) | pb_statutory 19.0.1.5.3 |
| Bank layouts (Payroll) | `pb_bank_layouts` | the hero's icon, title and line; its own page padding and tint (pb_settings style) | the counts, "Accounts in another person's name", the layout list and editor | pb_pay_delivery 19.0.1.9.2 |
| Group › Your group (main, tab) | `pb_group` | the title, line and back chip | refresh, History, Edit the group / Create your group, the rest of the room | pb_group 19.0.2.1.3 |
| Group › Exchange rates (main, tab) | P7a's list, unchanged | — | the list, Add, a quiet "More options" (the full rate list) | — |
| Application forms (Hiring) | `pb_hiring_forms` | the "Hiring set-up" crumb, title and line; on refusal, its "Back to Hiring set-up" button | Company story, templates, roles, preview, the question editor | pb_hiring 19.0.2.31.5 |
| Review forms (Talent) | `pb_review_forms_studio` | the title, line and back chip | the goal years and the five-step form | pb_review_forms 19.0.1.0.2 |
| Form builder › Field library (main, tab) | `pb_form_library` | the "Back to Settings" button, the title block | the numbers, filters, the field list and its editor | pb_form_studio 19.0.1.8.1 |
| Form builder › My Payobook page (main, tab) | `pb_page_builder`, in a window-high frame (its full-window overlay made a framed one, SF75) | the close cross (nowhere to close to) | the studio bar (Build / Preview / Discard / Publish), fields, the page, settings | pb_form_studio_portal 19.0.1.3.1 |
| Guided setup (main) | `pb_blueprint` | the back chip; "Close" while nothing is made yet; it never writes the address (SF76) | the six steps, the live pay, the status, "Save & close" once a draft exists | pb_blueprint 19.0.1.11.10 |
| Companies & Tenants › Companies (main, tab, platform only) | P7a's list, unchanged | — | the list, a quiet "More options" | — |
| Companies & Tenants › Tenants (main, tab, platform only) | `pb_tenants` | the fleet's eyebrow, title, line and back chip | Alerts, Refresh health, Send a notice, Features, Billing, In step with master, New tenant, the fleet | pb_tenants 19.0.2.5.3 |

Nothing is kept behind "Full screen": every screen is whole inside its step. "Full screen" (quiet, top right; in the
tab row for a tab step) opens the step's — or the open tab's — card exactly as the old Open button did.

pb_settings 19.0.1.19.0: the INPLACE entries; `kind: "tabs"` (a nested `SettingsInPlace` per tab, SF73); Full screen
takes a card id; a padlocked card never mounts; `.pbsf-embed--tall` frames (`calc(100vh - 150px)`, min 520 px) for
Formula Studio, Mapping, the page builder and the letter designer; page padding / empty hero resets for Bank layouts,
Documents and Approvals; actions keep their right edge when a title block is left out.

## 4. Walks

Local `sf_p8b_ui` (= `sf_p8a_ui` + `pb_review_forms`, `pb_tenants` + this branch), the walk user with a run-time password
(scratch file, deleted) and the roles the steps need; headless shell over CDP with a small HTTP driver (SF28/SF78: the
DevTools browser was held by another session).

| # | Local | Server copy |
|---|---|---|
| W1 | Guided setup: a scheme named and "Continue to pay rules" → "Draft · saved just now"; "Unfinished drafts: 0" → **1** on leaving, address untouched. Documents: "Make a copy for…" Cambodia → "Copy made…"; "Letters: 20" → **21**. Bank layouts: "Make our own copy" → "Your own copy is ready…"; "Layouts: 10" → **11**. Review forms: Save → "Saved."; "Forms: 0" → **1**. Application forms: "Copy as a new template" → "Forms: 30" → **31**. Group: "Create your group" → "Your group is saved." Field library: a field's help text edited and saved ("Saved. Everyone sees the change…"). Approvals: a route opened and a starting point chosen → the route builder inside the step, "Saved" (a draft; published routes unchanged). Formula Engine: "Clone" from its list → 15 configurations (was 14). Insurance & Tax: "Insurance policy" → the wizard → **held by the approval route** ("Sent for approval…", the screen's own rule); its Cancel / Done came back to the step (SF77). Tenants: drawn only (platform screen, nothing pressed). 0 address / title writes on every one | 10 main-page steps and tabs and 5 menu steps drawn, 0 address / title writes; Bank layouts "Make our own copy" → "Layouts: 10" → **11** |
| W2 | (P8a's list, unchanged) hover / focus open it at 260 px, pin → 246 px + stored "1", unpin → 56 px + "0" on a tabs step; side column hidden; 1280 / 1040 / 1039 / 700 / 390 px on Formula Engine, Integrations, Form builder, Companies & Tenants, Approvals, Guided setup: **no sideways scroll** (page, action, work, middle); ≤ 1039 px the list is the strip | 1280 / 1039 / 700 px on Insurance & Tax and Bank layouts: no sideways scroll |
| W3 | Payroll, People, Hiring, Talent: the builder gets the whole middle; Payroll's own rail (Runs) leaves Settings with a builder open | same menus drawn |
| W4 | First time (main): Formula Engine and Approvals are needed-first steps — the builder draws in place, footer "Back / Next: check and go live" | — |
| W5 | Tab row: on 15.08:1, off 4.57:1 (P7b's About tabs); Full screen 7.02:1; focus ring 2 px on both. Buttons inside the screens: before the SF79 fix, Mapping's scheme picker was **1.15:1** (white on grey) and Documents' primary button dark on purple — fixed; afterwards every button's font and colour equals its own screen's except a few unclassed 12–13.5 px labels and inputs (±1 px). Pre-existing on the screens' own pages, not touched: Approvals' tab labels and Field library's filter chips 4.41:1 | button look compared screen-by-screen on the copy: same result |
| W6 | Vietnamese: "Thư viện trường dữ liệu" / "Trang My Payobook", "Tích hợp" / "Ánh xạ", "Tập đoàn của bạn" / "Tỷ giá", "Toàn màn hình", "Thêm tùy chọn"; "Tenants" now "Đơn vị thuê bao" | — |
| W7 | console: 0 errors / warnings from the page (only the local copy's known noise: tour bundle 500, SharedWorker, website logo, SF6) | 0 from the page |

Screenshots were looked at and deleted.

## 5. Server test copy

`ops/claude_clone.sh up <13 modules>` (WHO "Opus SETTINGSFLOW P8b clone"; pb_tenants is not installed on p0clone): first
on `07917624f` (19:07–19:10 UTC), again on `bb0446a87` after the button-look fix (19:50–19:53 UTC); p0clone →
`claude_clone`, upgraded with **0 ERROR / CRITICAL** (pb_settings 19.0.1.19.0 … pb_group 19.0.2.1.3), `127.0.0.1:8099`
answered 200; the walk user's password and roles set on the copy only (odoo shell, password through stdin). W1–W3, W5,
W7 and the T2 spy walked through an ssh tunnel. `drop` 20:03 UTC: service inactive, database gone, `/tmp/claude-clone`
gone. Every START has its DONE (SF52). `odoo-server`, nginx and PostgreSQL were not touched.

## 6. Release

Deploy notes read first: no START open (the copy's pairs closed); the deployment log's only other pending row (Codex,
Payroll Inputs help: pb_import / pb_learn) lives in modules this release does not touch, so nothing was carried. The
storage tidy-up did not hold the lock.

`2026-12-07 20:03 UTC | Opus SETTINGSFLOW P8b | START … 20:12 UTC | DONE | <14 modules> | payobook,payobook_template,p0clone,rize,sudima | 513s down, 535s total | tier=normal commit=471653ce3 backup=nightly` —
**RESULT: OK** (8 December 2026, 7:03–7:12 am Sydney; module trees = `6967d1f20`).

**Versions** (installed = manifest on all five databases): pb_settings 19.0.1.19.0 · pb_formula_studio 19.0.1.218.4 ·
pb_approval_config 19.0.1.10.6 · pb_integrations 19.0.1.16.1 · pb_doc_studio 19.0.1.5.1 · pb_statutory 19.0.1.5.3 ·
pb_pay_delivery 19.0.1.9.2 · pb_group 19.0.2.1.3 · pb_hiring 19.0.2.31.5 · pb_review_forms 19.0.1.0.2 · pb_form_studio
19.0.1.8.1 · pb_form_studio_portal 19.0.1.3.1 · pb_blueprint 19.0.1.11.10; pb_tenants 19.0.2.5.3 on payobook (the other
four do not have it). Every upgrade EXIT=0 errors=0 (~90 s each); backups = last night's nightly; scheduled jobs
restored (64 / 42 / 51 / 94 / 92, same as before); all five warmed 200.

**Content**: the fourteen module trees on the server hash byte-identical to the commit (skipping `__pycache__`, `*.pyc`,
`.DS_Store`) — checked after the release and again after Codex's release at 20:17 UTC (pb_import, pb_learn), which
restarted the server while the live look was under way (its 502s are in that window, not ours). **Server log** since
20:03 UTC: 62,447 lines, 0 ERROR / CRITICAL.

**Live look on payobook.com** (QA login, password read at run time from the owner's notes, never written; only rail
steps, tab buttons and the First time / Later on switch pressed — no field, row or screen button): main › Formula
Engine, Approvals, Integrations (both tabs), Guided setup, Form builder (both tabs), Group (both tabs), Companies &
Tenants (both tabs); Payroll › Insurance & Tax, Bank layouts; People › Documents; Hiring › Application forms; Talent ›
Review forms — each draws inside its step with the slim list, Full screen in the corner (or the tab row), no fallback
sentence, 0 address / title writes. Console: 0 errors / warnings.

## 7. Deviations

1. **Host-side styles, not module styles.** The page-padding resets, the empty-hero flattening and the right-edge
   alignment of action rows live in `pb_settings` under `.pbsf-embed--builder` (as P8a did for `.pbim-page`), so the
   twelve modules change only templates (and three small JS guards). Opened on its own, no screen gets a new class or rule.
2. **Insurance & Tax's policy wizard** (pb_statutory) now returns to the Settings step when started from it (SF77). Not
   in the handover; without it the W1 save left Settings for the Statutory screen.
3. **A padlocked card never mounts** (P8a builders included): the step shows its facts and padlock row instead.
4. **Vietnamese "Tenants"** in pb_settings corrected to "Đơn vị thuê bao" (the step's own word).
5. **Guided setup**: leaving the step and coming back starts a fresh journey (the address is the Settings page's);
   the draft is kept and counted, and opens from Formula Engine's configuration list (SF76).
6. Formula Studio opened with no configuration opens its own configuration list pop-up, inside Settings too —
   unchanged behaviour of the screen (SF74).
7. **The screens' own button look given back inside Settings (SF79)** — not in the handover. The shell's base rule
   made every embedded screen's buttons 14 px / regular weight and recoloured some (two unreadable). Fixed in
   pb_settings only (the shell untouched), so it also corrects the P8a screens already live (Vendors, Access &
   delegation, Navigation, Pay scales, Journeys, Hiring set-up). Screens opened on their own are unaffected.

## 8. New gotchas (ledger)

SF73 the `tabs` kind; SF74 Formula Studio's arrival pop-up and slow start; SF75 the page builder's fixed overlay;
SF76 the guided setup's address memory; SF77 the policy wizard's way back; SF78 walk-script notes (slim list text,
menu lens doAction, the held DevTools browser); SF79 the shell's button rule inside embedded screens, and the answer.

## 9. For P8c

1. Tabs: `{kind: "tabs", more, tabs: [{id, card, label?: () => _t(…), spec: {kind: "builder", embed, card, more: false} |
   {kind: "list", list, card, more}}]}`. Tab labels come from the cards; a builder tab's Full screen is in the tab row.
2. A workbench that fills its parent (`height: 100%`) gets `clientAction(tag, "pbsf-embed--tall")` (frame) — add a
   `.pbsf-embed--tall > .<root>` rule if its root needs `height: 100%`. A full-window overlay (`position: fixed`) must be
   made `absolute` inside that frame (SF75).
3. Workflow Studio's iframe wrapper WRITES `props.action.context` — still P8c (give it a synthetic action or an
   embedded branch). Set up Workforce's shell-in-a-shell question is untouched.
4. Leave the main `hiring` category alone unless asked (P8a deviation 7).
5. Local databases kept: `sf_p8b_ui` (= `sf_p8a_ui` + `pb_review_forms`, `pb_tenants` + P8b walk data: a draft scheme
   "Walk scheme P8b", a cloned configuration, a group "Walk Group P8b", a Cambodia copy of the offer letter, an own bank
   layout copy, a 2029 review form, a "Standard (my version)" application form, a draft route, a held insurance policy)
   and `sf_p8b_base`; the test copies were dropped.
