# SETTINGSFLOW P8 — "Everything in place", part 3: the big builders inside Settings (handover)

Architect: Fable, 2026-12-08. Builders: Opus — **P8a, P8b, P8c run as three agents, three releases, in that order.**
Read first: `SETTINGSFLOW_PROGRAM.md`, `SETTINGSFLOW_LEDGER.md` (SF-R1…R18, SF1–SF66), **`SETTINGSFLOW_P7B_REPORT.md` §10
"For P8"** (`SettingsEmbed`, `{kind:"embed"}`, `WIDE_KINDS`, SF64 refresh-on-leave, `GsRowPanel`), `SETTINGSFLOW_P6_REPORT.md`
§8 and `SETTINGSFLOW_P7A_REPORT.md` §10 (`card:` keeps other cards of a category as Open), **`SETTINGSFLOW_INVENTORY.md`**
(Finding 1 = embed precedents, Finding 2 = what each builder reads and draws), the approved prototype
`docs/design/settings-inplace-poc.html` (Formula Studio and Approval matrix embeds, slim rail CSS L241–305, pin button
L658/L778), and `AGENTS.md` (binding).

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (fetch + rebase on
`origin/19.1` first).

## 0. Owner decision and standing rules
- SF-R18: every setting changes in the middle area. The big builders are shown **inside** the Settings page, reusing
  the existing screens (owner was told: "reuse, not rewrite") — no rebuilt copies.
- While a builder step is open, the Settings step list **shrinks to icons** (56 px). Hover or keyboard focus expands it
  as an overlay (260 px). A "Keep list open" pin button at the top of the list keeps it at 240 px; remember the choice
  per browser (try/catch around storage). The right-hand side column (progress + example) is hidden while a builder is
  open. Under 1040 px: single column, the list sits above as today.
- A quiet "Full screen" icon link in the builder's top-right corner may open the same screen as today (for people who
  want the whole window). It is an extra; the normal change never needs it.
- White-label: "Odoo" never in a user-visible string. Shell changes additive (SF-R9); Add employee / Leave policies /
  Workforce setup render byte-identical. Reader's own rights (SF-R8); each builder keeps its own gate and server checks.
- No live data change. Releases only in Sydney hours (Mon–Fri 01:00–12:59, Sat–Sun all day); if closed: row "Ready —
  waiting for release hours", push, report, stop. Never `abm`, never force-push, never `OWNER_APPROVED_RELEASE`.
- Watch for the server's storage tidy-up holding the release lock (SF66): wait for it, never stop it.

## 1. Shared seam (P8a builds it, P8b/P8c only add entries)
- A new INPLACE kind `builder` (`{kind:"builder", embed:"<name>", card?:"<card id>"}`) that mounts through
  `SettingsEmbed` and turns on the slim rail (key it on `WIDE_KINDS` or a sibling set). Builders are found at run time
  (`registry.category("actions").get(tag)` or the owner module's entry in `registry.category("pb_settings_embed")`) —
  pb_settings never imports them.
- Each builder that needs a change gets an **embedded mode in its own module**, additive and off by default: when
  `props.embedded` is true it hides its own back chip and page header/hero, never calls `setDisplayName`, never writes
  the URL (`router.pushState`, `updateActionState`), and reads its start values from props instead of
  `props.action.context` where it did. Opened as a normal client action it must behave exactly as today.
- After a builder step is left, facts and First time marks are re-read (SF64 already does this).
- Categories with several buttons (Integrations: connectors + mapping; Form builder: field library + page builder;
  Companies & Tenants; Group; About is done): show the builders as tabs inside the step (the About tabs in P7b are the
  precedent), not as Open buttons.

## 2. Split
| Part | Builders (inventory refs) | Why grouped |
|---|---|---|
| **P8a** | the shared seam + slim rail; Pay scales (`PbPayScreen` tab `scales`); Journeys; Report definitions (`PbReportBuilder`); Hiring set-up and Hiring › Countries (`PbHiringSetup`, `setupFocus:'countries'`); Access & delegation and Navigation (`pb_access_board`, `pb_lens:'screens'` via props); Vendors | already handle `embedded` (fully or partly) |
| **P8b** | Formula Engine (`pb_formula_studio`), Approvals (`pb_approval_matrix`), Integrations (connectors + Mapping as tabs), Documents (`pb_doc_studio`), Insurance & Tax (`pb_statutory`), Bank layouts, Group room (tab beside the exchange-rate list from P7a), Application forms (`pb_hiring_forms`), Review forms, Form builder (field library + page builder as tabs), Guided setup (`pb_blueprint` — must not push the URL when embedded), Tenants (platform only; tab beside the companies list) | need a new embedded mode each; if one agent cannot finish all twelve with walks, stop after a coherent subset, release it, and report what is left (the architect launches a continuation) |
| **P8c** | Workflow Studio (iframe wrapper writes `props.action.context` — give it a synthetic `{context:{}, params:{}}` action or an embedded branch); Set up Workforce (`SetupStudio` is itself a guided-studio shell: embedding it would put a shell inside a shell — design the least-surprising answer: e.g. render its steps' middle area only, or keep its own rail and hide the Settings rail entirely while it is open; write the choice in the report) and Attendance connectors (opens the studio's `clocks` step) | the two hard ones |

## 3. Tests (numbered; each part runs those that apply)
T1 every builder opened as a normal client action renders exactly as before (snapshot or byte check of its header;
   at least one test per builder touched).
T2 embedded: no back chip, no page header, no `setDisplayName`, no URL write (spy on router / action service).
T3 slim rail: wide kind toggles the class; pin state persists; side column hidden; no rail change for field/list steps.
T4 readers without the builder's gate get the step's facts + an explanation, never a broken mount.
T5 Workflow Studio (P8c) mounts without an `action` prop and does not throw.
T6 shell byte-identical for Add employee / Leave policies / Workforce setup (P8c: also the Workforce setup studio
   opened on its own).
T7 no "Odoo" in new user-visible strings; `.pot` + `vi_VN.po` updated (SF16); PoFileReader parse clean.
Run the touched suites before/after; report the failing-name diff (no new failing name).

## 4. Walks (local first — `sf_p7b_ui` etc. kept; then the server test copy `ops/claude_clone.sh`, SF51/SF52)
W1 each builder in its part: open the step, do one real edit and save inside it, leave the step, see facts refresh.
W2 slim rail: hover, keyboard focus, pin, unpin, reload keeps the pin; side column gone; at 1040 px and 700 px single
   column with no page-level sideways scroll.
W3 inside the menu hubs (People, Hiring, Workforce, Insights) the builder gets the full middle (SF49) and the hub's own
   navigation still works.
W4 First time mode still works on every page touched. W5 contrast ≥ 4.5:1, focus visible. W6 Vietnamese. W7 console
   clean. Delete every screenshot.

## 5. Release (AGENTS.md) — per part
PENDING row on `19.1` ("Settings in place, part 3a/3b/3c — In preparation") when you start; ready after §4; release in
hours with `WHO="Opus SETTINGSFLOW P8x" tools/release.sh normal "<modules>" "<modules>"`; verify all five DBs (versions,
byte-identical trees, clean log), look-only check on payobook.com as the QA user; move the row to Released. Carry
another row only if the log marks it clone-checked and ready and it lives in a module you must release — say so.

## 6. Report — `SETTINGSFLOW_P8A_REPORT.md` / `P8B` / `P8C`
Commits; tests before/after; T/W results; per builder: what its embedded mode hides, what still shows, anything kept
behind "Full screen" and why; release time + versions or "waiting for hours"; deviations; gotchas SF67+ in the ledger;
"For the next part" notes. P8c's report also lists every Settings step that still has an Open button (target: none
except "Original application settings" and the platform-only links) and every Learn lesson whose Show-me anchor
pointed at a removed Open button (input for the Learn catch-up).
