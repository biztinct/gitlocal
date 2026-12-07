# SETTINGSFLOW P8a — report ("everything in place", part 3a: the builder seam, the slim list, and the builders that already had an embedded mode)

Built from `SETTINGSFLOW_P8_HANDOVER.md` §0, §1, the P8a row of §2 and the P8a parts of §3–§6, in worktree
`gitlocal-worktrees/settingsflow` (branch `settingsflow`). Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF67–SF72).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `7feb5db52` | deployment log: P8a in preparation |
| `2bb0fcb71` | SETTINGSFLOW P8a: the builder seam, the slim list, nine builder steps (+ ledger SF67–SF72) |
| `32e43c789` | deployment log: P8a ready — **released** (module trees = `2bb0fcb71`) |
| this commit | this report, deployment log (released) |

## 2. Tests (local, `~/odoo19`, copies of `sf_p7a_base`)

Same command both sides: `-u pb_settings,pb_hiring,biz_access --test-enable --test-tags /pb_settings,/pb_hiring,/biz_access`.
Before = `7feb5db52`'s three modules (`git archive`) in a folder ahead of the worktree (database `sf_p8a_tb`); after =
this branch in the **real layout** (worktree only, database `sf_p8a_tr`).

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 259 | **272** (`test_settings_p8a`, 9 tests) — all pass |
| pb_hiring | 803 | 803 |
| biz_access | 322 | 322 — all pass |
| **result line** | 1028 run — 13 failed, 4 errors | 1037 run — 11 failed, 2 errors |

**Failing-name diff: none new.** The 13 names failing on both sides are all pb_hiring and were failing before
(`TestRecruitPrivacy` ×4, `TestRegistersP9` ×2, `TestTheOffer` ×2, `TestA3SourceGates.test_t1`, `TestClientReview`,
`TestRecruitInterviewsP5.test_07b`, `TestRecruitJoining.test_11`, `TestTheCover.test_t7` — local data / no Google /
no outgoing mail, untouched by this phase). The 4 names only "before" are frozen-folder artefacts (they walk sibling
folders or the icon registry from the frozen copy: pb_settings `TestSettingsHomes.test_t1`, `TestStepWords.test_t4`;
pb_hiring `TestRecruitForms.test_20`, `TestA3SourceGates.test_every_icon_name…`), as in P6/P7a/P7b.

One earlier test amended (listed, not hidden): `TestInPlaceStatic.test_t10` — the INPLACE count 36 → 45.

| # | Test | Where | Result |
|---|---|---|---|
| T1 | static: each of the nine steps is `{kind: "builder", embed, more: false}` and each embed name has a finder; Hiring set-up's header and page name are dropped only on `inSettings` (the Hiring menu's own Set-up tab keeps both); the access board reads `startLens` first and the action's context otherwise, in both places (SF68). **Run time, before code (port 8070) vs this branch (8069), same database**: Hiring set-up, Access board on its Screens lens, Vendors, Journeys and Pay scales opened as normal client actions — the header's outerHTML hashes identical, same lens, same page name | `test_settings_p8a` + walk | pass |
| T2 | static: `findBuilder` always passes `embedded: true, inSettings: true` then the step's own values; `SettingsEmbed` empties breadcrumbs and `setDisplayName`; none of the twelve builder files writes `router.pushState` / `replaceState` / `updateActionState`. **Run time**: a spy on the router and on `history` while opening each of the nine builder steps — 0 calls, page name and address unchanged | test + walk | pass |
| T3 | static: `BUILDER_KINDS`, `builderStep`, `railClass`, the pin row, every storage call in try/catch, every slim-list rule under `.pbsf.pbsf--builder`, the 1040 px breakpoints, no bare `min(` (SF14). Walk: see W2 | test + walk | pass |
| T4 | a plain user: `pb.hiring.get_setup` → AccessError (the screen shows its own "Hiring set-up is for the hiring team"), `pb.pay.scales.get_scales` → `allowed: False` + a plain reason, `pb.vendors.get_head` → AccessError. A screen whose module is absent → `unavailable()` → facts + Open. A screen that throws while starting → the step's sentence + Full screen, the page keeps working (walk with a forced broken screen, SF70) | test + walk | pass |
| T5 | (P8c) | — | — |
| T6 | pb_guided_studio not changed at all (static: no `pbsf`, `builder`, `pinned` in the shell's files). Run time: Add employee **9,721** chars, Leave policies **18,302**, Workforce setup **29,298** — identical hashes before/after | test + walk | pass |
| T7 | 8 new words, none says "Odoo"; each in `pb_settings.pot` AND `vi_VN.po` with `#. odoo-javascript`; `PoFileReader` parse clean (1,048 entries each) | test + parse script | pass |

## 3. What each builder shows inside Settings

| Step (page) | The screen | Hidden inside Settings | Still shows | Builder module changed? |
|---|---|---|---|---|
| Pay scales (People) | the Pay screen's Scales tab (`pb_pay_tabs` → `PbPayScales`) | the Pay screen around it (its tabs, header, back chip) | the scales, grades, steps, rises, "New pay scale" | no |
| Journeys (People; main page when People is absent) | `pb_journeys` | header and back chip (its own `embedded`) | refresh, Checklists, Letters, Start a journey, the board | no |
| Report definitions (Insights) | the Insights lens `PbReportBuilder` (`card.embed`) | — (it never had a page header) | the "Build a report" band with New report, My reports, examples, the builder | no |
| Hiring set-up (Hiring) | `PbHiringSetup` (registered by pb_hiring in `pb_settings_embed`) | the header (title, line, "Back to the hiring board") — `inSettings` only | the cards and every section | pb_hiring 19.0.2.31.4 |
| Countries (Hiring) | the same, `setupFocus: "countries"` | same | the page scrolled to Countries (SF71) | same |
| Access & delegation (main) | `pb_access_board` | the h2 (its own `embedded`), back chip (empty breadcrumbs) | headline, See it as, every lens | no |
| Navigation (main) | the same board, `startLens: "screens"` | same | the Screens lens | biz_access 19.0.1.14.3 |
| Vendors (main) | `pb_vendors_board` | the h2, back chip | everything else | no |

Nothing is kept behind "Full screen": every builder is whole inside the step. "Full screen" (top-right, quiet) opens
the step's card exactly as the old Open button did (Back returns to the step), for people who want the whole window.

## 4. The slim list (W2)

| Width | Builder step | Other steps |
|---|---|---|
| ≥ 1040 px | list = 56 px of icons; hover or keyboard focus opens it over the page at 260 px (the middle does not move); "Keep list open" pins it at 240 px; side column hidden | unchanged (236 px list, side column) |
| < 1040 px | one column; the list above as a sideways strip (as on phones today); no pin | unchanged |

The pin is remembered per browser (`localStorage pbst.rail.pinned`, every read and write in try/catch).

## 5. Walks

Local `sf_p8a_ui` (= `sf_p7b_ui` + `pb_report_builder` installed + this branch), walk user with a run-time password
(scratch file, never in the repo; deleted at the end) and the roles the steps need, headless shell over CDP (SF28: the
DevTools browser was held by another session; port 9455).

| # | Local | Server copy |
|---|---|---|
| W1 | Vendors: "Add a vendor" → "Walk Agency P8a" saved ("… has been added to the register"); leaving the step → "Vendors: 0" became "Vendors: 1". Pay scales: "New pay scale" → "Walk scale P8a" made; "Scales: 0" → "Scales: 1". Countries: "Set up Vietnam" → Add it ("Vietnam added. Fill the lines that are not set."); "Countries: 0" → "Countries: 1". Report definitions: an example opened and saved ("Report saved."); "Saved reports: 0" → "Saved reports: 1". Journeys: Start a journey for a person ("Journey started — 11 step(s)…"); "Running now: 7" → "Running now: 8". Navigation: an entry switched onto the menu and back off (the board's own messages); "Entries: 13" stays 13 (it counts all entries). Access & delegation and Hiring set-up open and draw | Vendors: "Walk Agency P8a" added inside the step, "Vendors: 0" → "Vendors: 1" on leaving; every builder step draws (Journeys' start-a-journey walk needs a person p0clone does not have — not run there) |
| W2 | hover 56 → 260 px, stage stays at x 236; focus on a step opens it, outline 2 px #5A4BB0; pin → 240 px column, `aria-pressed` true, stored "1"; reload keeps it; unpin → 56; 1280 / 1040: slim, no sideways scroll (page, root and stage); 1039 / 700: one column, the list a strip, no sideways scroll; a list step (Job structure) keeps the 236 px list and its side cards | same results: 56 / 260 on hover / 240 pinned, kept after reload; 1280, 1040, 1039, 700 px no sideways scroll |
| W3 | People, Hiring, Insights: the builder gets the whole middle (1,169–1,184 px at 1440); Journeys' Checklists button leaves Settings, "Back to People settings" returns to the Journeys step; the People menu's own rail (Employees) still works with a builder open | same (1,169–1,249 px middles); Checklists → "Back to People settings" → the Journeys step; the People rail works |
| W4 | First time on People: Pay scales opened from "Ready with defaults" — slim list, side gone, footer "Back / Next: Pay bands" | — |
| W5 | "Full screen" 4.41:1 at first (muted grey on the canvas) → darker grey, now **7.02:1**; "Keep list open" 6.34:1; focus ring visible on both | — |
| W6 | Vietnamese: "Giữ danh sách mở", "Toàn màn hình", titles "Giữ mở toàn bộ danh sách cài đặt", "Mở riêng màn hình này, toàn màn hình"; steps "Thang lương", "Hành trình" | — |
| W7 | console: 0 errors / 0 warnings from the page on every walk (the only line: the local copy's missing website logo, a 500 for a file not in the local filestore — environment); the forced-broken walk logs the one expected warning | 0 from the page (the copy's missing website logo only) |

Screenshots were looked at and deleted.

## 6. Server test copy

`ops/claude_clone.sh up pb_settings,pb_hiring,biz_access` (WHO "Opus SETTINGSFLOW P8a clone", commit `2bb0fcb71`):
17:55–17:58 UTC, p0clone → `claude_clone`, upgraded with 0 ERROR / CRITICAL (pb_settings 19.0.1.18.0, pb_hiring
19.0.2.31.4, biz_access 19.0.1.14.3), `127.0.0.1:8099` answered 200; the walk user's password and roles set on the copy
only (odoo shell, password through stdin, never on the server's disk); W1–W3, W7 and the T2 address-bar spy walked
through an ssh tunnel (all 8 builder steps: 0 router / history calls). `drop` 18:03 UTC: service inactive, database
gone, `/tmp/claude-clone` gone. Every START has its DONE (SF52). `odoo-server`, nginx and PostgreSQL were not touched.

## 7. Release

Deploy notes read first: no START open (the copy's pairs closed), last release Opus P7b 17:12 UTC; the deployment log
had no other pending row, so nothing else was carried. The storage tidy-up did not hold the lock this time.

`2026-12-07 18:04 UTC | Opus SETTINGSFLOW P8a | START … 18:12 UTC | DONE | pb_settings,pb_hiring,biz_access | payobook,payobook_template,p0clone,rize,sudima | 496s down, 509s total | tier=normal commit=32e43c789 backup=nightly` —
**RESULT: OK** (8 December 2026, 5:04–5:12 am Sydney; module trees = `2bb0fcb71`).

**Versions** (installed = manifest on all five databases): pb_settings 19.0.1.18.0 · pb_hiring 19.0.2.31.4 ·
biz_access 19.0.1.14.3. Every upgrade EXIT=0 errors=0 (~90 s each); backups = last night's nightly; scheduled jobs
restored (same counts before and after: 64 / 42 / 51 / 94 / 92); all five warmed 200.

**Content**: the three module trees on the server hash byte-identical to the commit (skipping `__pycache__`, `*.pyc`,
`.DS_Store`): pb_settings `5a20b1fc…`, pb_hiring `744462a1…`, biz_access `9125a21b…`. **Server log** since 18:04 UTC:
1,337 lines, 0 ERROR / CRITICAL; only the start-up's usual warnings (`_sql_constraints`, a model without `_description`,
"no translation language detected").

**Live look on payobook.com** (QA login, password read at run time from the owner's notes and never written; only rail
steps clicked and the page's own First time / Later on view switch — no field, switch, row or button touched): main ›
Access & delegation, Navigation (Screens lens), Vendors; People › Pay scales, Journeys; Hiring › Hiring set-up,
Countries; Insights › Report definitions — each draws inside its step with the 56 px list, no side column, Full
screen in the corner, no fallback sentence. Console: no new message. The Vendors board shows "the filter panel could
not load" for the QA login (it may not read vendor records: "You are not allowed to access 'Vendor'") — **the same when
the Vendors board is opened on its own**, so pre-existing for this login, not caused by this phase.

## 8. Deviations

1. **No shell change.** The slim list, the pin and the hidden side column are all `pb_settings` styles hung on a new
   `.pbsf--builder` class that only a builder step adds; `pb_guided_studio` is not touched (stays 19.0.1.9.0).
2. **Two props, not one** (SF67): builders get `embedded: true` (the hub-lens contract) and `inSettings: true`
   (Settings-only chrome). Hiring set-up's header hides on `inSettings`, because the Hiring menu's Set-up tab already
   passes `embedded` and shows its header.
3. **Pay scales mounts the Scales tab's own component**, not the Pay screen (SF69) — no change to pb_pay or
   pb_pay_scales.
4. **Report definitions keeps its "Build a report" band**: it is the screen's toolbar (it holds New report), not a page
   header.
5. **Countries scrolls itself** to its card on arrival (the door's existing behaviour), which moves the step's question
   out of view (SF71). Accepted.
6. **A broken screen never breaks the page**: `SettingsBuilder` catches it (OWL `onError`) and shows one sentence and
   the Full screen door. Not in the handover; added for T4 "never a broken mount".
7. The main `hiring` category (drawn on the main page only where the Hiring menu is absent — never on the five sites)
   keeps its Open buttons; its builders get tabs in P8b with the other multi-card categories if wanted.
8. No Learn lesson pointed at the Open buttons removed here (the steps' titles and places are unchanged); nothing
   changed in Learn.

## 9. New gotchas (ledger)

SF67 `embedded` is already set for hub tabs — Settings-only chrome keys on `inSettings`; SF68 the access board's start
lens is set twice; SF69 Pay scales is a tab: mount its component; SF70 the `onError` fallback and how to test it;
SF71 a builder that scrolls itself on arrival; SF72 the page-title order flips with load timing.

## 10. For P8b — how to add a builder

1. **INPLACE** (`pb_settings/static/src/js/settings_inplace.js`): one line per step ref (both refs if the card also
   shows on the main page): `"<ref>": { kind: "builder", embed: "<name>", props?: {…start values}, card?: "<card id>", more: false }`.
   `props` are the screen's start values that today come from `action.context` (e.g. `startLens`, `setupFocus`).
   `card:` keeps the step's OTHER cards as Open buttons (P7a) — for a category with several screens use tabs instead
   (see 5).
2. **Finding the screen**: either add a finder to `BUILDERS` in the same file (`() => clientAction("<tag>")` for a
   client action; return `{Component, props?, className?}` or null), or — better when the module has to change anyway
   — register it from the owning module: `registry.category("pb_settings_embed").add("<name>", { Component })`. A
   `pb_settings_embed` entry wins over `BUILDERS`. pb_settings must never import the module (T1 checks the imports).
3. **The screen's embedded mode**, in its own module, additive: `findBuilder` always passes `embedded: true` and
   `inSettings: true`. Key Settings-only hiding on `props.inSettings` (SF67) — `embedded` is already true when the
   screen is a hub tab. In that mode: no own header / hero / back chip (a `HubBackChip` from `hubBack(props)` without
   `pb_back` hides itself already: `SettingsEmbed` empties breadcrumbs), never `setDisplayName` (also neutralised by
   `SettingsEmbed`), never `router.pushState` / `updateActionState` (pb_blueprint does — guard it), and start values
   from props when `props.action` is absent. Opened as a client action nothing may change: check the header's
   outerHTML before/after (§2 T1).
4. **Styles**: the screen's page padding and height are reset by `.pbsf-embed--builder > .pbim.pbim-page` (and
   `.pbim.pbrb`); a screen that fills its parent with `height: 100%` and inner scrolling needs its own rule there. The
   shell's `.pbim.pbgs` base rules (h1–h3 margins, `p { margin: 0 }`, `button { font: inherit }`) reach inside —
   look at the screen after mounting it.
5. **Several screens in one category** (Integrations: connectors + Mapping; Form builder; Companies & Tenants;
   Group): add a `tabs` variant to the builder kind modelled on the About tabs (`pbsf-tabs` in `settings_inplace.xml`,
   `state.tab`), one `findBuilder` per tab, each built ONCE (keep the found object; a fresh props object per repaint
   redraws the whole screen).
6. **Tests**: add the refs to `_BUILDERS` and the module files to `_SCREEN_FILES` in `test_settings_p8a.py`, bump the
   INPLACE count in `test_settings_inplace.test_t10`, add new words to `.pot` + `vi_VN.po` with `#. odoo-javascript`.
7. **Pitfalls**: a Dialog body cannot be mounted (SF61: split it); Workflow Studio WRITES `props.action.context`
   (P8c); a screen with its own guided-studio shell (Set up Workforce) is P8c's design question; leaving a builder step
   already re-reads its facts (SF64) — nothing to add.
8. **Local databases**: `sf_p7a_base`, `sf_p7a_walk`, `sf_p7b_ui` kept; this phase's `sf_p8a_ui` (= `sf_p7b_ui` +
   `pb_report_builder` + P8a, with walk data: a vendor, a pay scale, a hiring country, a saved report, a journey) kept
   for P8b; the two test copies were dropped.
