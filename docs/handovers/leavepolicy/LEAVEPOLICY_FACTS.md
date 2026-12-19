# LEAVEPOLICY — code facts for the "Leave policies" guided studio

Read-only study, 2026-12-01. **Every `path:line` is at `4eb26dfac` = `origin/19.1`** (read from the clean
worktree `/private/tmp/pb-india-leave-20261201`, no uncommitted changes). The main checkout is ~256 commits
behind: read code with `git show origin/19.1:<path>`, never from the main working tree.
Do not re-derive what is written here. Anything not confirmed is marked **NOT VERIFIED**.

White-label rule (binding on the build): the word "Odoo" never appears in a user-visible string
(labels, help, toasts, errors, menu/action names, `.po` msgstr). Technical identifiers keep it.

Short names:

| Short | Path |
|---|---|
| `pol.py` | `pb_timeoff/models/rize_policy.py` (1,232 lines) |
| `pol.xml` | `pb_timeoff/views/rize_policy_views.xml` (71 lines, very long lines) |
| `nh.js` | `pb_new_hire/static/src/js/new_hire_studio.js` (1,703) |
| `nh.xml` | `pb_new_hire/static/src/xml/new_hire_studio.xml` (1,272) |
| `nh.scss` | `pb_new_hire/static/src/scss/new_hire_studio.scss` (787) |
| `rp.js` | `pb_new_hire/static/src/js/record_panel.js` (187) |
| `ls.py` | `pb_leave_setup/models/leave_setup.py` (976) |
| `ls.js` / `ls.xml` | `pb_leave_setup/static/src/js/leave_setup.js` (541) / `static/src/xml/leave_setup.xml` (562) |

---

## A. The guided three-column studio as built (the pattern to clone)

### A.1 Lineage and file map

- **F1** Lineage: `pb_workforce_setup` "Setup Studio" (WFSETUP P1) is the original; `pb_new_hire` cloned its
  shell with the prefix `pbnh-` (nh.scss:1-9: "The shell (top bar, rail, stage, right panel, toast, skeleton,
  breakpoints) is cloned from the Workforce setup studio with the prefix `pbnh-`"). nh.js:7-9 says the same
  for the JS mechanics ("one `load()`, sequence-guarded replies, the `api` object handed to every step, the
  step in the URL — WS4 — and the studio's own toast").
- **F2** Workforce setup studio: `pb_workforce_setup/static/src/js/setup_studio.js` (507), `setup_util.js`,
  `step_*.js` ×7, `preview_panel.js`, `takeover.js`, `xml/setup_studio.xml` (1,408), `scss/setup_studio.scss`
  (941). Prefix `pbws-`; grid `232px minmax(0,1fr) 320px` (setup_studio.scss:124-126); action tag
  `pb_workforce_setup_studio` (setup_studio.js:507), old tag `pb_workforce_setup` taken over with
  `{ force: true }` (`takeover.js:89`).
- **F3** Updates flow (UPDFLOW, 29 Nov) copied the tokens again under a THIRD prefix `pbu-fl-`
  (`pb_updates/static/src/scss/updates_flow.scss:1-27`, same hex values and `Manrope` display stack) and is
  a **two**-column variant (`grid-template-columns: 232px minmax(0, 1fr)`, updates_flow.scss:126). It is a
  `patch(PbUpdatesDesk.prototype, …)` (`pb_updates/static/src/js/updates_flow.js:29`), not a separate
  studio component. It imports nothing from `pb_new_hire`.
- **F4** New Hire Studio files (all `pb_new_hire/static/src/`): `js/new_hire_studio.js` (root),
  `js/studio_util.js` (helpers), `js/record_panel.js` (right column), `js/step_who|role|pay|sched|docs|welcome|check|soon.js`
  (one OWL component per step), `js/takeover.js` (old-door handover), `xml/new_hire_studio.xml` (all
  templates), `scss/new_hire_studio.scss` (one stylesheet). Asset order: `pb_new_hire/__manifest__.py:96-110`
  (scss, util, steps, record panel, root, takeover, xml). A new file must be added there by hand.

### A.2 Page skeleton (templates and classes)

- **F5** Root template `pb_new_hire.Studio` (nh.xml:8). Root element `<div class="pbim pbnh" t-ref="root">`
  (nh.xml:9) — `.pbim` pulls in the kit tokens (F17), `.pbnh` scopes everything.
- **F6** Top bar `<header class="pbnh-top">` (nh.xml:10-28):
  - `<HubBackChip back="back" tone="'light'"/>` (nh.xml:11) — the Back button; `this.back = hubBack(this.props)` (nh.js:132).
  - Breadcrumb `.pbnh-crumb` with **static** text "People › Employees › **Add employee**" (nh.xml:12-16);
    the path parts carry `.pbnh-crumb-path` and are hidden under 600px (nh.scss:760).
  - Meter `.pbnh-prog` = `<b t-esc="progressLine"/>` + `.pbnh-bar` with `<i t-att-style="progressStyle"/>`
    (nh.xml:18-23). `progressLine` = `_t("%(done)s of %(total)s steps done", …)` (nh.js:1374-1376);
    `progressStyle` = `width:${done/total*100}%` (nh.js:1377-1379); `doneCount` counts `status(key).state === "done"` (nh.js:1371-1373).
  - "Skip to the end" button (nh.xml:24-27): hidden on the last step and after a result, `t-att-disabled="!ready"`,
    title from `skipTitle` (nh.js:1691), click `skipToEnd()` → `go("check")` only if `ready` (nh.js:1407-1411).
- **F7** Body `.pbnh-work` (nh.xml:81) = three children: `<nav class="pbnh-steps">` (rail, nh.xml:82-99),
  `<main class="pbnh-stage">` (nh.xml:102-120), `<aside class="pbnh-card pbnh-pv">` (nh.xml:125-127).
  Variants: loading skeleton (nh.xml:30-45), access refusal / load error / "no team" cards use
  `.pbnh-work.pbnh-work--one` (single column, max 640px, nh.scss:101).
- **F8** Rail (nh.xml:82-99): group headings are hard-coded by step number — `<h3 t-if="step.n === 1">Required</h3>`,
  `step.n === 4` → "Optional, with defaults", `step.n === 7` → "Finish" (nh.xml:84-89; uppercase is CSS,
  nh.scss:105). Each step is a `<button>` with `t-att-class="stepClass(step)"` (`pbnh-step is-<state>[ is-cur]`,
  nh.js:1367-1370), `aria-current="step"` on the current one, `<span class="pbnh-dot">` holding a tick icon
  when done else the number (nh.xml:93-96), and `<span class="pbnh-step-t"><b>title</b><small>status text</small></span>` (nh.xml:97).
- **F9** Stage (nh.xml:102-120): one step component at a time by `t-if/t-elif` on `nh.step`, each given
  `api="api"`; under it the nav row `.pbnh-nav` (nh.xml:111-119): ghost "‹ previous step title" button and the
  primary button whose label is `current.next` ("Next: role and place"…) with a Ctrl+Enter hint.
- **F10** Step header pattern (copy per step template), e.g. nh.xml:270-276:
  ```xml
  <div class="pbnh-step-in"><div class="pbnh-q"><div class="pbnh-q-t">
    <div class="pbnh-eyebrow">Step 2 of 7 · required</div>
    <h1 tabindex="-1" t-esc="heading"/>
    <p>…lead line…</p>
  ```
  The eyebrow text is **typed per template** (nh.xml:171, 273, 484, 625, 807, 929, 1142), not generated.
  Cards are `.pbnh-card` (+ `.pbnh-pad` / `.pbnh-col`), card headers `.pbnh-cardh` with `<h3>` + `.pbnh-sub`.
- **F11** Right panel `pb_new_hire.RecordPanel` (nh.xml:1186-1270), component `RecordPanel` (rp.js:12):
  - Header `.pbnh-pv-h`: ring avatar `.pbnh-ring` with `--v:<percent>` (conic gradient, nh.scss:578-586) around
    initials; `.pbnh-lab` "The record so far", name, role line (nh.xml:1187-1196). Percent = filled share of 9
    draft facts (rp.js:45-52).
  - Key/value rows `.pbnh-facts` (2-col grid, nh.scss:592-595) from `facts` (rp.js:53-67), empty value shows "Not set".
  - "Payroll-ready" checklist `.pbnh-ready` (nh.xml:1205-1212; icons `is-y` green / `is-w` amber / `is-n` faint, nh.scss:596-601).
  - "Who does what" bar `.pbnh-split` + legend `.pbnh-splitl` (nh.xml:1213-1224; colours you=primary,
    them=teal, other `#E59A2F`, nh.scss:506-512).
  - "Paid by" tinted card `.pbnh-pvpaid.is-set|is-warn` (nh.xml:1225-1229; teal tint / amber tint, nh.scss:602-606).
  - Dark example card `.pbnh-pvo` "A month's payslip · example" inside `.pbnh-pvslot aria-live="polite"`
    (nh.xml:1231-1267), four states from `slip` (rp.js:119-166): `wait` (grey hint line), `load` (shimmer
    skeleton), `no` (`.pbnh-pvno` reason + fix + "Go to step N" link), ok (month line, rows grid, "Take-home"
    total, sums line, notes). A stale answer stays visible dimmed (`.is-stale` opacity .5, nh.scss:649).
- **F12** Extras in the root template: in-page leave dialog `.pbnh-scrim/.pbnh-dlg` (nh.xml:130-140), studio toast
  `.pbnh-toast-slot` (nh.xml:142-150; `toast()` nh.js:1666-1675, 7 s, kinds ok/info/error).

### A.3 Grid, sticky and breakpoints (nh.scss)

- **F13** `.pbnh-work { display:grid; grid-template-columns: 236px minmax(0,1fr) 328px; gap:20px; align-items:start; padding:20px }` (nh.scss:97-100).
- **F14** Sticky: top bar `position: sticky; top: 0; z-index: 20` (nh.scss:58-62); rail `position: sticky; top: 72px` (nh.scss:104);
  right panel `position: sticky; top: 72px; max-height: calc(100vh - 88px); overflow-y: auto; overscroll-behavior: contain` (nh.scss:571-576).
  The root `.pbim.pbnh` itself is the scroller: `height:100%; overflow-y:auto` (nh.scss:38-40); `go()` scrolls `this.root.el` to top (nh.js:1395-1396).
- **F15** Breakpoints (nh.scss:734-777):
  - ≤1180px: two columns `210px minmax(0,1fr)`; the panel drops under the stage in column 2, `position: static`, no max-height (nh.scss:735-739).
  - ≤820px: one column; the rail becomes a horizontal scrolling row of pill buttons, headings and status lines hidden; h1 22px; progress bar and Ctrl+Enter hint hidden (nh.scss:740-751).
  - ≤600px: breadcrumb path hidden (only the bold page name stays) plus per-step tweaks (nh.scss:752-772).
  - `prefers-reduced-motion`: all animation/transition off (nh.scss:773-776).

### A.4 Design tokens actually used

- **F16** Tokens are declared **module-locally** on `.pbim.pbnh` (nh.scss:11-35), each mapped onto the kit's
  `--pbim-*` variable with a literal fallback. Same table exists as `--pbws-*` (setup_studio.scss:24-37) and `--pbu-fl-*` (updates_flow.scss:3-27).

| Role | Variable (nh.scss line) | Resolves to (kit value wins where mapped) |
|---|---|---|
| Ink / headings | `--pbnh-ink` (:12) → `--pbim-text` | `#1B1733` (kit; fallback `#1E1B2E`) |
| Muted text | `--pbnh-muted` (:13) | `#64748B` |
| Faint (rail headings, labels) | `--pbnh-faint` (:14) | `#94A0B4` (module literal) |
| Line / line2 | `--pbnh-line` (:15) / `--pbnh-line2` (:16) | `#E2E8F0` / `#EEF0F6` |
| Canvas | `--pbnh-canvas` (:17) → `--pbim-bg` | `#F5F6FA` (kit; fallback `#F4F5FB`) |
| Card | `--pbnh-card` (:18) | `#FFFFFF` |
| Primary / hover | `--pbnh-p` (:20) / `--pbnh-p-h` (:21) | `#5A4BB0` / `#4A3D96` |
| Primary soft / light | `--pbnh-p-soft` (:22) / `--pbnh-p-light` (:23) | `#EDEAF8` / `#CBC2EE` |
| Dark example card bg | `--pbnh-p-dark` (:24) | `#241F52` (text `#fff`; eyebrow/labels `#BDB6E6`; month/sums `#D8D3F2`; rules `rgba(255,255,255,.14)`, nh.scss:644-668) |
| Done green / soft | `--pbnh-ok` (:25) / `--pbnh-ok-soft` (:26) | `#2E7D4F` / `#E3F2E9` (kit; fallback `#E4F3EA`) |
| Amber warn / soft | `--pbnh-warn` (:27) / `--pbnh-warn-soft` (:28) | `#B45309` / `#FDF1DD` (module literals — NOT the kit's `#D97706`) |
| Error / soft | `--pbnh-err` (:29) / `--pbnh-err-soft` (:30) | `#DC2668` / `#FCE7EF` |
| Teal (auto-filled, "them") | `--pbnh-teal` (:31) / soft (:32) | `#0F8B8D` / `#E0F2F2` (module literals; kit teal `#0F766E` unused) |
| Card radius | `--pbnh-r` (:33) | `14px` (inner cards/hints 12px, inputs 9px, buttons 10px) |
| Shadow (current step, dialog) | `--pbnh-shadow` (:34) | `0 1px 2px rgba(30,27,46,.05), 0 8px 24px rgba(30,27,46,.06)` |
| Display font | `--pbnh-display` (:35) | `'Manrope','Inter',system-ui` — see gotcha F92 |
| Body | `.pbim.pbnh` (:42-43) + `.pbim` (import_kit.scss:57) | Inter, 14px / 1.5 |

| Text role | Rule (nh.scss) |
|---|---|
| Page title h1 | `.pbnh-q h1 { font-size:27px; font-weight:800; line-height:1.15 }` (:136); 22px ≤820px (:748) |
| Eyebrow | `.pbnh-eyebrow { 12px; 600; color: primary; letter-spacing:.06em; uppercase }` (:135) |
| Rail group heading | `.pbnh-steps h3 { 11px; 600; .08em; uppercase; faint }` (:105) |
| Rail step title / status | `b 13.5px 600` / `small 12px muted`, done→green, warn→amber (:118-123) |
| Panel label | `.pbnh-lab { 11px; 600; .08em; uppercase; faint }` (:143); "The record so far" is primary-coloured (:588) |
| Card title | `.pbnh-card h3 { 15px; 700 }` (:141) |
| Example total | `.pbnh-pvo-tot > b { 800 22px display }` (:665) |

- **F17** Kit tokens: `pb_import_kit/static/src/scss/import_tokens.scss:8-54` (SCSS vars) emitted as CSS vars by
  `@mixin pbim-root-vars` (:58-…) and applied on `.pbim` (`pb_import_kit/static/src/scss/import_kit.scss:55-57`,
  which also sets `font-family: "Inter", …`). Inter is self-hosted (`pb_import_kit/static/src/scss/fonts.scss:19-25`).
  `pb_theme` / `biz_theme` hold no studio tokens (grep for `pbnh-|pbws-` finds nothing there).

### A.5 State machine

- **F18** Steps: `const STEP_KEYS = ["who","role","pay","sched","docs","welcome","check"]` (nh.js:38) and
  `stepList()` (nh.js:96-106) returning `{key, n, req, title, next}` per step. `this.steps = stepList()` (nh.js:131).
- **F19** One reactive state `this.nh = useState({...})` (nh.js:134-164): `step`, `draft` (`blankDraft()`, nh.js:108-119),
  `auto` (field holds a suggestion), `touched`, `seen` (steps visited), `fieldErr`, server answers, `example`, `toast`, `dialog`…
  Every child gets one `api` object (nh.js:168-223) with `nh` getter, `set/patch/go/next/send/status/…`.
  Children do `this.nh = useState(this.props.api.nh)` (e.g. `step_who.js:21`, rp.js:19).
- **F20** Status per step: `status(key)` (nh.js:1296-1366) returns `{state: "done"|"todo"|"warn"|"soon", text}`.
  Rule shape: not ready → `warn` + what is missing; ready but never visited (`!nh.seen[key]`) → `todo` + "Suggested. Check it";
  ready and visited → `done` + a one-line summary of the answer (e.g. `"%(name)s, starts %(day)s"`, nh.js:1301).
  Readiness getters: `whoReady` (nh.js:1252-1255), `roleReady` (:1256-1259), `payReady` (:1286-1291),
  `ready = who && role && pay` (:1292), `sendable = ready && no own-field gaps && no doc gaps` (:1294).
- **F21** Navigation: rail click `go(step.key)` (nh.xml:92); `go()` marks the old step seen, sets `nh.step`,
  writes the step into the URL with `this.props.updateActionState?.({ step: key })`, persists, scrolls the root to top
  (nh.js:1384-1401). `next()` (nh.js:1402-1406), prev/next from `this.steps[current.n ± …]` (nh.js:1380-1382).
  Ctrl/Cmd+Enter = `primary()` (next, or send on "check"); Enter in an input moves to the next input (nh.js:1437-1485).
  On step change the new `<h1>` takes focus (`focusHeading`, nh.js:1415-1434).
  Initial step from the URL (`router.current.step` when the action matches) or `context.pb_nh_step` (nh.js:251-260).
  Leaving with an unsent draft asks via `useSetupAction({ beforeLeave })` (nh.js:227, 1639-1653).
- **F22** Drafts: **nothing is saved on the server before Send** (nh.js:11-17). The draft is mirrored to
  `sessionStorage` key `pb_nh_draft:<company>:<user>` (nh.js:274-306; try/catch for blocked storage), restored in
  `load()` with an "Your unsent hire was kept…" toast (nh.js:354-370), cleared on Send / "Add another person" / Leave.
  Contrast: the Workforce setup studio SAVES to the server per step and registers per-step leave guards that save
  before the step changes (`setup_studio.js:11-14, 305-320`).
- **F23** Server replies are sequence-guarded: `ask(key, method, args, apply)` drops late replies (nh.js:434-446);
  `later(key, ms, fn)` is the debounce helper (nh.js:447-450).
- **F24** Final step "Check and add": `StepCheck` (`step_check.js:19`, template nh.xml:1077-1183) lists rows with
  "Change" buttons that jump back to the step+field, then a launch card whose big primary button is disabled
  unless `canSend` (nh.xml:1175-1179). `send()` (nh.js:1511-1544) calls `MODEL.send(sendDraft, sendFiles)`;
  a refusal `{ok:false, step, field, message}` jumps to the step/field and toasts (nh.js:1520-1529).
- **F25** Server side is an `AbstractModel` `pb.new.hire` (`pb_new_hire/models/studio.py:119-121`), gate
  `_gate()` → `require_hr(self.env)` (:125-126), `load(prefill)` (:297). No draft model.

### A.6 The live example on the right

- **F26** JS: `EXAMPLE_INPUTS` (nh.js:78-79) — a change to any of these calls `refreshExample()`; debounce
  `EXAMPLE_MS = 500` (nh.js:80); `refreshExample` / `runExample` (nh.js:481-536): only when `exampleReady`
  (nh.js:462-467); ONE request in flight, a change while in flight re-runs on return, an answer for an outdated
  draft is never shown, a `{busy:true}` answer is retried every 600 ms up to 8 tries (nh.js:89-90, 527-530).
  Call: `this.orm.silent.call("pb.new.hire", "payslip_example", [draft])` (nh.js:515).
- **F27** Server: `payslip_example(draft)` (`pb_new_hire/models/payslip_example.py:113-137`) whitelists `EXAMPLE_KEYS`
  (:56-63), never raises except `AccessError` (any other exception → `{ok:false, reason, fix}`), logs `took_ms`.
  `_example()` (:211-291): builds REAL records inside `with self.env.cr.savepoint(): … raise _Rollback()` (:245-258)
  then `invalidate_all()`; a transaction advisory lock `pg_try_advisory_xact_lock` (:179-189) makes a second
  concurrent example answer "busy"; results cached 5 min / 256 entries per worker (:84-87, `_example_key` :294).
  Docstring :1-29 explains the "rollback-style preview" rule (FACTS_CORE §F).
- **F28** For leave policies this heavy pattern is not needed if pure maths helpers exist (section C): a
  plain RPC returning numbers, debounced the same way, is enough.

### A.7 Opening the studio, sidebar, back

- **F29** Client action: `pb_new_hire/views/studio_action.xml:6-10` — `ir.actions.client` id `action_new_hire_studio`,
  name "Add employee", `tag` `pb_new_hire_studio`, `path` `add-employee`. Registered at nh.js:1703
  (`registry.category("actions").add("pb_new_hire_studio", NewHireStudio)`). Constants `ACTION_XMLID`,
  `STUDIO_TAG`, `MODEL` in `studio_util.js:20-22`.
- **F30** "takeover": the Employees screen's button opens the OLD tag
  (`pb_people/static/src/js/people.js:324`: `doAction({type:"ir.actions.client", tag:"pb_onboard_wizard", …})`);
  `takeover.js:22-41` re-registers `pb_onboard_wizard` with `{ force: true }` to a tiny `NewHireDoor` that
  `doAction(ACTION_XMLID, { stackPosition: "replaceCurrentAction", additionalContext })` on mount. Template
  `pb_new_hire.Door` (nh.xml:155-159). Nothing in the owning modules is edited.
- **F31** Sidebar: the Payobook rail stays visible for any action whose tag/xmlid starts with `pb_` or whose
  `res_model` starts with `pb.` (`pb_sidebar/static/src/js/pb_sidebar.js:188-206`, test at :201). Both the current
  `pb.leave.policy.edition` window and a new `pb_…` client tag keep it.
- **F32** Back: `HubBackChip` / `hubBack(props)` / `goBack(action, back)` in `pb_hub/static/src/js/hub_nav.js:149-155, 182-190, 208-240`.
  Without an explicit `context.pb_back` the chip walks the native breadcrumb stack and hides itself on a direct entry.
  Studio's "Back to Employees" uses `goBack` with a fallback xmlid (nh.js:1632-1636).

### A.8 Reuse verdict

- **F33** **Nothing is shared as a studio kit.** Shell JS (state, rail, status, nav, toast, dialog, storage),
  the XML skeleton, and the SCSS (tokens, grid, rail, panel, dark card, breakpoints) are **module-local** in each
  studio under its own prefix (`pbws-`, `pbnh-`, `pbu-fl-`). No shared SCSS partial (`@import` / `@use`: none in
  nh.scss or setup_studio.scss), no shared OWL shell component.
- **F34** Shared pieces that CAN be imported:
  - Tokens: `.pbim` root vars (`pb_import_kit`, F17) — put `class="pbim <prefix>"` on the root.
  - Icons: `ic(name, size)` in `pb_import_kit/static/src/js/import_icons.js:382-388` (Lucide paths in `IC`, :6-…;
    unknown name silently draws a tick). It returns a NEW `markup()` each call → use a cached wrapper:
    `icon()` in `pb_pay_builder/static/src/js/pay_format.js:7-13` (what `pb_new_hire` uses, studio_util.js:15),
    `pbfIcon()` in `pb_filter_kit/static/src/js/filter_kit.js:46-56` (what `pb_leave_setup` uses, ls.js:23, 103;
    unknown name falls back to the filter icon), or `pb_timeoff/static/src/js/pbto_icons.js` (its own `IC`).
  - Navigation: `HubBackChip`, `hubBack`, `goBack` (`pb_hub`, F32). Both `pb_timeoff` and `pb_leave_setup` already depend on `pb_hub`.
  - Money/number formatting: `money`, `moneyNumber` (`pay_format.js:16-30`) — requires depending on `pb_pay_builder`.
  - Quiet board pieces `pb_import_kit.QuietGlance` / `pb_import_kit.QuietSteps` (t-call templates,
    `pb_import_kit/static/src/xml/quiet_board.xml:26, 38`; SCSS `quiet_board.scss`) — board pieces, not a rail.
  - `biz_theme`'s `vu_progress_rail` is a horizontal form-statusbar widget (`biz_theme/static/src/js/vu_progress_rail.js:1-21`), not this rail.
- **F35** To build a second studio you copy: the shell part of nh.js (state, `api`, `status`, `go/next/skipToEnd`,
  URL step, `beforeLeave`, toast, dialog, `ask/later`), `stepList()`, the root template + one template per step,
  the RecordPanel template, and from nh.scss the token block (:11-56), top bar (:57-70), buttons (:72-95),
  grid/rail/stage (:96-175), fields (:176-…), right panel (:570-606), dark card (:642-685), fail/toast/dialog/
  skeleton (:686-733), breakpoints (:734-777), keyframes (:778-787) — under a NEW prefix (grep it free first;
  the precedent tests that, nh.scss:5-6). Plus the static test file (F37).

### A.9 i18n and tests pattern

- **F36** i18n: template text is plain text nodes (nh.xml:2-4 header: "Translatable text is plain text nodes,
  one sentence per line; sentences with values come from _t() getters"); JS uses
  `import { _t } from "@web/core/l10n/translation";` with a LITERAL first argument and `%(key)s` / `%s` values.
  Catalogues: `pb_new_hire/i18n/vi_VN.po`, `id_ID.po`, `pb_new_hire.pot`. PO entry rules (from
  `docs/handovers/joining/JOINING_FACTS.md:265-268`): each entry needs `#. module: <m>`, `#. odoo-python` or
  `#. odoo-javascript`, `#: code:addons/<m>/<path>:0`; append entries as plain text; export with `odoo-bin i18n export`.
- **F37** Static tests to clone: `pb_new_hire/tests/test_static.py:45-127`, class `TestNewHireStatic`,
  tag `('post_install','-at_install','newhire')`: S1 no vendor name in js/xml/scss/manifest/python `_()` messages (:47-69),
  S2 every icon name exists in `IC` (:71-83), S3 no emoji (:85-88), S4 exact `_t` import + literal argument (:90-98),
  S6 every `_t` string is in the `.pot` (:100-116), S5 action tags (:118-127).
- **F38** Python test bases: `NewHireCommon` (`pb_new_hire/tests/test_new_hire.py:17`), example tests
  `tests/test_payslip_example.py`. **No JS/hoot tests or tours exist** (`find pb_new_hire -name "*.test.js"` → none;
  no `static/tests`). Front-end proof in this repo is a browser walk with the console open.
- **F39** Test command convention (quoted from `docs/handovers/joining/JOINING_FACTS.md:265`):
  "`odoo-bin -c <conf> -d <db> -u <modules> --test-enable --test-tags /<module> --stop-after-init`; tags
  `@tagged('post_install','-at_install','<tag>')`". Local runtime (`docs/handovers/paybuilder/PAYBUILDER_FACTS.md:511-516`):
  `~/odoo19`, `./venv/bin/python odoo/odoo-bin -c odoo-local.conf`, `./runtests.sh <module> [db]`;
  `--test-enable` hangs after "post-tests" (stop it), and post_install tests run only for `-u`'d modules (ledger NH39).
  `docs/handovers/updatesflow/UPDFLOW_BUILD_HANDOVER.md` does **not** contain the command line.

---

## B. Leave policies today

### B.1 The door from "Kinds of leave" (`pb_leave_setup`)

- **F40** Kinds of leave = client action `pb_leave_setup.action_pb_leave_kinds`, tag `pb_leave_kinds`
  (`pb_leave_setup/views/leave_setup_actions.xml:8-11`; component `PbLeaveKinds`, ls.js:55-56, registered ls.js:541).
  No menu on purpose (comment :3-7: "the stock Time Off menus are pruned for every tenant user (FACTS finding 1)").
  Doors: Settings › HR card (sequence 42) and ⌘K rows 3830/3840 (`pb_leave_setup/static/src/js/leave_setup_palette.js:30-67`).
- **F41** "Leave policies" button (added TODAY in `832271697`): ls.xml:41-43
  `<button t-if="state.board.manage_policies" class="pbim-btn ghost" t-on-click="openPolicies">` + icon `bookOpen` + "Leave policies".
  `openPolicies()` → `this.action.doAction("pb_timeoff.action_policy_editions")` (ls.js:99-101). No context, no domain.
- **F42** Who sees it: `manage_policies = self.env.su or self.env.user.has_group('hr_holidays.group_hr_holidays_manager')`
  (ls.py:348, in `get_board`, ls.py:322-371). Note an `hr.group_hr_manager` who may edit kinds (`WRITE_GROUPS`, ls.py:31-34)
  does NOT see it unless also a Time Off administrator.
- **F43** What it opens: `pb_timeoff.action_policy_editions` (pol.xml:61) — `ir.actions.act_window`,
  name **"Absence Policy Editions"**, `res_model pb.leave.policy.edition`, `view_mode kanban,list,form`, no
  domain/context. Views: list `policy_edition_list` (pol.xml:3-5: name, company (multi-company group), country,
  effective_from, effective_to, state badge), kanban `policy_edition_cards` class `pb-policy-cards` (pol.xml:6-15:
  country, state badge, name, company · effective_from, "N days per year"), form `policy_edition_form` (pol.xml:16-43).
- **F44** The form (pol.xml:17-42), class `pb-policy-form`: header buttons "Create next edition"
  (`action_new_edition`, only when published) and "Publish edition" (`action_publish`, only when draft), both
  `groups="hr_holidays.group_hr_holidays_manager"`, statusbar on `state`; static heading "Leave policy"
  (pol.xml:18); two top groups (name, code, company, country, full_time_only | effective_from, effective_to,
  source_effective_date, source_reference, published_by, published_at) (pol.xml:19); notebook pages:
  **Annual balance** (three `.pb-policy-panel` cards: "Annual grant" = annual_days, joiner_proration, month_cutoff
  [shown only if either proration is half_month]; "Carry forward" = carry_basis, carry_cap, opening_cap + carry_example
  box when service-based; "Leaving the company" = exit_proration, exit_divisor "Salary divisor", exit_cashout_cap
  "Cash-out limit (days)") (pol.xml:21-39); **Rules** (editable one2many list + popup form, pol.xml:40);
  **Overtime**, **Workflow**, **How calculation works** (static explanatory text) (pol.xml:41).
  Every field except `effective_to` carries `readonly="state == 'published'"`; `rule_ids` is readonly when published.
- **F45** "Set by your leave policy" chip (table row): ls.xml:145 `<span t-if="kd.policy" class="pblk-tag">`;
  `kd.policy = bool(kind.pb_policy_category)` (ls.py:315) — i.e. ANY kind with a policy category, whether or not a
  published edition exists. The drawer's lock is computed differently: `locks.policy = self._policy_bound(kind)`
  (ls.py:569) where `_policy_bound` = has category AND any published edition exists in the kind's company (any
  company if the kind has none) (ls.py:286-296); banner "Pay and how the days build up are set by your leave policy."
  (ls.xml:241-243, `payLocked` ls.js:298). Server enforcement: pay change refused "How this kind is paid is set by
  your leave policy." (ls.py:670-676), earning refused "How this kind is earned is set by your leave policy." (ls.py:714-715).
- **F46** Set-up check on Kinds of leave: `checks.pay_open` lists switched-on kinds with unconfigured pay
  **excluding** policy kinds (`('pb_policy_category','=',False)`, ls.py:333-337, 361-365); `checks.no_start` = people
  without a start date for building-up kinds (ls.py:374-391). Switching a kind on with undecided pay is allowed
  when it has a policy category (ls.py:795-803). The monthly earning job ignores policy kinds
  (`_pb_ls_earns`, `pb_leave_setup/models/leave_type.py:80-88`).
- **F47** Sidebar/palette: no `pb_sidebar` record, no ⌘K row and no Settings card leads to policies
  (grep of `pb_sidebar`, `pb_settings`, `pb_hub`, `pb_timeoff/data/pb_sidebar.xml` for "polic" → nothing leave-related).
  The only Payobook door is the F41 button. Stock menus: "Absence Policy Editions" under Time Off › Configuration
  (pol.xml:67, seq 70, manager group). Platform admins (`base.group_system`) also see it in Settings'
  "application settings" list, which lists every visible menu under a "Configuration" parent
  (`pb_settings/models/pb_settings.py:281-301`, called from `pb_settings/static/src/js/settings_hub.js:769`).

### B.2 Model `pb.leave.policy.edition` (pol.py:70-656)

- **F48** `_name 'pb.leave.policy.edition'`, `_description 'Effective absence policy edition'`, `_order 'effective_from desc, id desc'` (pol.py:71-73). No `_rec_name` override (uses `name`). No `mail.thread`.
- **F49** Fields (pol.py:75-116, 155-156):

| Field | Type | Default | Label / help / selection |
|---|---|---|---|
| `name` | Char req | — | (auto "Name") |
| `code` | Char req, index | `'ABSENCE'` | (auto "Code") — the **policy family** key (F60) |
| `company_id` | M2O res.company req, index | `env.company` | |
| `country_id` | M2O res.country req | — | |
| `effective_from` | Date req | — | |
| `effective_to` | Date | — | the only field writable after publishing (F52) |
| `source_effective_date` | Date | — | help "Date stated by the source policy, separate from system activation." |
| `source_reference` | Char **req** | — | (auto "Source Reference") |
| `state` | Selection req | `'draft'` | `draft` "Draft", `published` "Published" |
| `rule_ids` | O2M `pb.leave.policy.rule` | — | `copy=True` |
| `full_time_only` | Boolean | `True` | (auto "Full Time Only") |
| `annual_days` | Float | `20` | "Annual grant (days)" |
| `carry_basis` | Selection req | `'fixed'` | "Carry limit": `fixed` "Fixed limit", `service` "Per calendar year of service"; help "Service increases at each January opening after the joining year." |
| `opening_cap` | Float | (0) | "Opening balance limit (days)"; help "Maximum grant plus carry. The full annual grant is reserved first. Enter 0 for no limit." |
| `month_cutoff` | Integer | `15` | "Mid-month cutoff"; help "A joiner starting on or before this day earns the whole month. A later start earns half." |
| `exit_proration` | Selection req | `'review'` | "Leaving month": `review` "Review partial months", `half_month` "Half-month cutoff"; help "With the cutoff, service through the cutoff earns half a month. Later exits earn the full month. Only the portion worked in the joining year counts." |
| `carry_example` | Char, compute | — | "Maximum carry (days)" → text `"Years 1–4: a · b · c · d"` (pol.py:123-128) |
| `carry_cap` | Float | `8` | "Carry allowance (days)"; help "The fixed limit or the number of days allowed per calendar year of service." |
| `exit_divisor` | Float | `30` | (auto "Exit Divisor"; form says "Salary divisor") |
| `exit_cashout_cap` | Float | `60` | (auto; form says "Cash-out limit (days)") |
| `joiner_proration` | Selection req | `'review'` | "Joining month": `review` "HR review required", `daily` "Calendar-day proportion", `monthly` "Whole calendar months only", `half_month` "Half-month cutoff" |
| `workflow_mode` | Selection req | `'email_form'` | `email_form` "Manager email and completed leave form", `portal` "Policy-owner-approved portal equivalent" |
| `workflow_authority_ref` | Char | — | (auto "Workflow Authority Ref") |
| `interpretation_notes` | Text | — | |
| `overtime_policy_enabled` | Boolean | — | "Enforce policy overtime controls" |
| `overtime_monthly_limit` | Float | `40` | |
| `overtime_annual_limit` | Float | `200` | |
| `overtime_extended_limit_authority` | Char | — | "Annual-limit exception authority"; help "Required evidence of eligible industry treatment before using the 300-hour annual limit." |
| `published_by` | M2O res.users, readonly, copy=False | — | |
| `published_at` | Datetime, readonly, copy=False | — | |

- **F50** Constants in full (pol.py:18-34):
  ```python
  MANAGER = 'hr_holidays.group_hr_holidays_manager'
  CATEGORIES = [('annual','Annual / privilege'), ('wellness','Sick / wellness'), ('hospitalization','Hospitalization'),
    ('maternity','Maternity'), ('paternity','Paternity'), ('miscarriage','Miscarriage'), ('adoption','Adoption'),
    ('childcare','Childcare'), ('bereavement','Bereavement'), ('marriage','Marriage'), ('menstrual','Menstrual'),
    ('child_marriage',"Child's marriage"), ('family_death','Family death'), ('household_death','Household death'),
    ('baptism','Child baptism / khitan'), ('surrogacy','Surrogacy'), ('unpaid','Unpaid absence')]
  TREATMENTS = [('unconfigured','Needs pay review'), ('paid','Paid'), ('unpaid','Unpaid'), ('partial','Partially paid')]
  FUNDING = [('unconfigured','Needs funding review'), ('employer','Employer'), ('external','External benefit'),
    ('mixed','Employer and external'), ('none','No pay')]
  ```
- **F51** Constraints and exact messages:
  - SQL `_version_unique = unique(code, company_id, country_id, effective_from)` → "A policy edition already starts on this date." (pol.py:158-159) — **includes drafts**.
  - `_check_overtime_policy` (pol.py:146-154), only when enabled: "Policy overtime requires a monthly limit up to 40 and an annual limit of 200 or 300 hours." / "Record verified industry authority before enabling the 300-hour annual limit."
  - `_check_policy` (pol.py:161-181): "Policy end must not precede its start." / "Entitlements and caps must be non-negative; the exit divisor must be positive." (annual_days, carry_cap, exit_cashout_cap ≥ 0; exit_divisor > 0) / "The opening balance limit must cover the annual grant. Use 0 for no limit." (opening_cap ≥ 0 and, if set, ≥ annual_days) / "Choose a cutoff from 1 to 27 so every month has two parts." (only when either proration is `half_month`) / "Published policy editions must not overlap." (published editions of the same code+company+country with overlapping date ranges).
  - Access helper `_manager(env)` (pol.py:37-39): unless `env.is_superuser()` (true under `sudo()`) or Time Off administrator → AccessError "Only a Time Off administrator can change policy or post entitlements."
- **F52** Lifecycle:
  - `create` (pol.py:193-198): `_manager`; any `state != 'draft'` → "Create a draft edition, then publish it."
  - `write` (pol.py:183-191): `_manager`; if ANY record in `self` is published: only `{'effective_to': <non-empty>}` is allowed, else "Published policy rules are frozen. Create a new edition."; and `effective_to < fields.Date.today()` → "A published edition cannot be closed retrospectively." **Applies under sudo too** (only `_manager` is bypassed).
  - `unlink` (pol.py:200-204): `_manager`; published → "Published policy editions cannot be deleted."
  - `copy` (pol.py:206-211): state draft, `effective_from = max(today, self.effective_from) + 1 day`, `effective_to False`, name + " (revision)"; rules copied (`copy=True`), published_by/at not copied.
- **F53** `action_new_edition` (pol.py:213-220): `ensure_one`, `_manager`, `draft = self.copy()`, returns an act_window
  `{'name': 'New policy edition', 'res_model': self._name, 'res_id': draft.id, 'views': [(False,'form')], 'target': 'current'}`.
- **F54** `action_publish` (pol.py:222-235): `_manager`; per row: advisory lock `hashtext('pb.leave.edition:<company>:<country>:<code>')`;
  skip if already published; no rules → "Add policy rules before publishing."; `workflow_mode == 'portal'` without
  `workflow_authority_ref` → "Record the policy owner approval for replacing email and form steps."; then
  `write({'state':'published','published_by':uid,'published_at':now})` (overlap check runs in `_check_policy`). Returns `True`.
  It does NOT check effective_from vs today, nor rule pay configuration. To publish a successor you must FIRST set
  `effective_to` on the current published edition (proven by `test_create_next_edition_preserves_published_rules`,
  `pb_timeoff/tests/test_rize_policy.py:14-24`, and `_service_policy`, :106-112).
- **F55** `_carry_limit(service_years)` (pol.py:118-121):
  ```python
  limit = self.carry_cap * (max(0, service_years) if self.carry_basis == 'service' else 1)
  return min(limit, max(0, self.opening_cap - self.annual_days)) if self.opening_cap else limit
  ```
  Callers pass `service_years = <opening/cutover year> − <service start year>` (calendar-year difference, not completed years).
  Test: carry 8, service, cap 45, annual 20 → years 0..5 = `[0, 8, 16, 24, 25, 25]` (test_rize_policy.py:117).
- **F56** `_compute_carry_example` (pol.py:123-128): `_('Years 1–4: %(one)g · %(two)g · %(three)g · %(four)g', …)` from `_carry_limit(1..4)`.
- **F57** `_carry_start(employee, employment_start=None)` (pol.py:130-138): only for `carry_basis == 'service'` and no
  date passed, reads `employee.sudo().date_of_joining` then `first_contract_date`; none → ValidationError
  "Add the employee’s joining date to calculate the service limit."; returns `to_date(employment_start)` (may be `None` on fixed basis).
- **F58** `_half_months(start, end, is_exit=False)` (pol.py:140-144), pure:
  `begin = start.month - 1 + (0.5 if start.day > month_cutoff else 0)`; `finish = end.month - (0.5 if is_exit and end.day <= month_cutoff else 0)`; returns `finish - begin`.
- **F59** `_rule_for(category)` (pol.py:237-239): first rule with that category (`unique(edition_id, category)` guarantees ≤1).
  `_seed_rize_policy` (pol.py:241-316): manager only; **refuses unless `env.cr.dbname == 'rize'`**; countries VN/IN/SG/ID;
  start must be ≥ today; idempotent on (code `RIZE_TIMEOFF`, company, country, effective_from); creates the edition
  (carry_cap 6 for ID else 8, overtime enabled for VN, long interpretation notes), a hard-coded rule table per country
  (pol.py:275-302), binds leave types, publishes. `_bind_policy_types(mappings)` (pol.py:318-332): for
  `{category: leave_type_id}` writes `pb_policy_category`, pay treatment/fraction/funding from the rule, and
  `pb_policy_country_id` on the leave type; refuses other-company / other-country types.

### B.3 Model `pb.leave.policy.rule` (pol.py:659-720)

- **F60** Fields:

| Field | Type | Default | Label / help |
|---|---|---|---|
| `name` | Char req | — | |
| `edition_id` | M2O edition req, cascade, index | — | |
| `company_id` | related `edition_id.company_id`, stored | — | |
| `category` | Selection `CATEGORIES` req | — | |
| `quantity` | Float | — | help "Zero means no numerical cap, not zero entitlement." |
| `counting` | Selection req | `'working'` | `working` "Scheduled working days", `calendar` "Calendar days", `months` "Calendar months" |
| `limit_period` | Selection req | `'event'` | `year` "Per calendar year", `event` "Per event" |
| `max_request_days` | Float | — | |
| `medical_after_days` | Float | — | |
| `event_evidence_required` | Boolean | — | |
| `review_reason` | Text | — | help "An unresolved interpretation blocks approval until an authorized exception is recorded." |
| `source_pages` | Char | — | |
| `pay_treatment` | Selection `TREATMENTS` req | `'unconfigured'` | |
| `paid_fraction` | Float | `1` | |
| `pay_funding` | Selection `FUNDING` req | `'unconfigured'` | |
| `employer_paid_fraction` | Float | `0` | help "Explicit employer continuation for mixed funding, from 0 to 1." |

- **F61** Constraints: SQL `unique(edition_id, category)` → "Only one rule per category and edition is allowed." (pol.py:682);
  `_check_rule` (pol.py:684-693): "Rule quantities must be non-negative and pay fractions between zero and one."; when
  both pay fields are configured, `_classification()` errors (pol.py:42-67): "Leave payment or funding is not
  configured." / "Leave paid fraction must be between zero and one." / "Employer continuation cannot exceed the leave
  paid fraction." / "Unpaid leave must use No pay funding; paid leave needs a funding source." (`paid` forces fraction 1,
  `unpaid` 0; `employer` funding → employer fraction = fraction; `external`/`none` → 0).
- **F62** Lifecycle: `create` — `_manager`; edition published → "Published policy rules are frozen." (pol.py:700-706);
  `write` — published → "Published policy rules are frozen. Create a new edition."; moving into a published edition →
  "Cannot move a rule into a published edition." (pol.py:708-714); `unlink` — published → "Published policy rules cannot be deleted." (pol.py:716-720).

### B.4 Choosing an edition for a person and date

- **F63** `hr.employee` fields (pol.py:839-847), all `groups='hr.group_hr_user'`: `pb_leave_policy_id` M2O edition
  "Absence policy family", domain `[('state','=','published'),('company_id','=',company_id)]`;
  `pb_policy_full_time_confirmed` Boolean "Full-time policy eligibility verified"; `pb_policy_eligibility_review_ref` Char.
  Writing/creating any of the three needs `_manager` (pol.py:855-864); constraint "Employee absence policy belongs to another company." (pol.py:849-853).
- **F64** `_pb_policy_for_date(on_date)` (pol.py:866-875): takes the ASSIGNED edition only as a family pointer and
  searches `[code = assigned.code, company = employee.company, country = assigned.country, state published,
  effective_from <= d, (effective_to False or >= d)]`, limit 1. So `code` = **policy family**: editions of one family
  (same code + company + country) succeed each other in time; people stay assigned to whichever edition record they
  were given. Same search duplicated in `pb_updates/models/updates_leave_desk.py:161-175`.
- **F65** `full_time_only` + `pb_policy_full_time_confirmed`: blocks postings (pol.py:396-397 "Verify full-time
  eligibility before posting an entitlement."), payroll metrics (pol.py:911-914), approvals (pol.py:1092-1093 "HR must
  verify full-time policy eligibility."), sheet opening balances (`updates_leave_desk.py:379-382`).
- **F66** Counting "who uses this policy" (no stored count exists). People on the family of edition `E`:
  `hr.employee` domain `[('pb_leave_policy_id.code','=',E.code), ('pb_leave_policy_id.country_id','=',E.country_id.id), ('company_id','=',E.company_id.id)]`
  (needs `sudo()` or `hr.group_hr_user`; `active_test` as wanted). People pointing at exactly this record:
  `[('pb_leave_policy_id','=',E.id)]`. Precedent count: `_leave_policy_people` (`updates_leave_desk.py:544-552`).
  Kinds of leave bound to E's rules: `hr.leave.type` (with `active_test=False`)
  `[('pb_policy_category','in',E.rule_ids.mapped('category')), '|', ('pb_policy_country_id','=',E.country_id.id), ('pb_policy_country_id','=',False), '|', ('company_id','=',E.company_id.id), ('company_id','=',False)]`
  — binding is by category+country only, there is NO foreign key from a kind to an edition (**domain NOT VERIFIED by a run**).
  Requests under E: `hr.leave` `[('pb_policy_rule_id.edition_id','=',E.id)]`.

### B.5 Kinds of leave ↔ rules, and what a request enforces

- **F67** `hr.leave.type` fields (pol.py:953-973): `pb_policy_category` Selection(CATEGORIES) "Policy category";
  `pb_policy_country_id` "Policy employment country" (help "Absence policy country, independent of nationality and the
  legal company address."); `pb_policy_code` Char "Policy type reference", unique ("A policy type reference already exists.");
  plus `pb_pay_treatment`/`pb_paid_fraction`/`pb_pay_funding`/`pb_employer_paid_fraction` (the kind's own pay, used
  when a request has no rule). Shown on the stock leave-type form group "Payroll and policy" (pol.xml:54-56, manager only).
- **F68** Binding at request time: `hr.leave.create` sets `pb_policy_rule_id = employee._pb_policy_for_date(start)._rule_for(leave_type.pb_policy_category)`
  (pol.py:997-1014); a write to substantive facts re-resolves it and clears the exception stamp (pol.py:1041-1046).
  Payroll pay share comes from `rule._pay_classification()` (else the kind's own fields) in
  `_pb_payroll_classification` (pol.py:1058-1068); a `review_reason` without a recorded exception makes it an error.
- **F69** `_pb_validate_policy` (pol.py:1070-1151), run on create into an approved state and on write to `validate1/validate`:
  1. No rule but the person has an edition → "This leave type has no applicable policy rule. Ask HR to map its category."
  2. Kind's policy country ≠ edition country → "Choose the leave type for the employee employment country."
  3. A terminal settlement closed this year → "This annual leave employment episode is closed by payroll settlement…"
  4. `edition.full_time_only` and not confirmed → "HR must verify full-time policy eligibility."
  5. `edition.workflow_mode == 'email_form'` and no `pb_policy_evidence_ref` → "Record the manager email and completed leave form evidence before approval."
  6. `rule.review_reason` and no exception → "HR interpretation is required: %s".
  7. Units = calendar days if `counting == 'calendar'` else `number_of_days` (`months` is treated like working days here).
  8. `max_request_days` exceeded → **"The annual leave maximum is ten working days; record an authorized emergency exception."** (hard-coded wording for every rule).
  9. `medical_after_days` exceeded without `pb_policy_medical_ref` → "A medical certificate reference is required for this consecutive absence."; ID wellness and any miscarriage always need it.
  10. `event_evidence_required` → eligibility verified + event key + event date, else "HR must verify event eligibility and record its reference and date."
  11. `limit_period` year (must not span a year boundary) or event (same `pb_policy_event_key`) → sum with other approved requests; `quantity` cap applies to every category **except `annual` and `maternity`** → "The request exceeds the policy entitlement for this year or event."
  12. Annual ≥ 10 days needs evidence ref (hard-coded 10) → "Advance manager notice is required for ten days of annual leave."
  13. Hard-coded category rules: paternity (male, within 1 year, ≤2 blocks, ≤2 events), adoption (woman, child < 1), childcare (SG citizen child < 7, 3 months' service), marriage once a year, maternity via `_pb_validate_maternity` (pol.py:1153-1180: India 182/84 days by surviving children, VN 6 months (+1 per extra child), ID 3 months and always needs an exception, SG 28-day / IN 56-day lead) — `rule.quantity` is overridden for IN/VN/ID.
  Exceptions are recorded with `action_record_policy_exception` (pol.py:1049-1056; "HR Head / CEO" authority, hard-coded selection pol.py:993).

### B.6 Consumers of every edition and rule field (outside the form)

- **F70** Edition fields:

| Field | Read at | What it changes for a person |
|---|---|---|
| `name` | pol.py:416 (allocation name `'<edition> · <kind> · <year>'`) | Names the leave grants the policy creates. |
| `code` | pol.py:158, 176, 226, 394, 872; updates_leave_desk.py:171-172, 199 | Decides which editions are one family, so which one applies on a date. |
| `company_id` | pol.py:176, 326, 389; record rules (F78) | Limits who and which kinds it can apply to. |
| `country_id` | pol.py:328, 391, 395, 873, 1079-1081, 1104, 1155; `pb_timeoff/models/pb_timeoff.py:112-113`; `pb_comp_ben/models/benefit.py:100-102`; ls.py:118-121; updates_leave_desk.py:180, 572-573 | Decides the person's country of work for leave (which kinds they are offered) and country-specific rules. |
| `effective_from` / `effective_to` | pol.py:175-181, 346-349, 433-434, 471-472, 522, 874-875; `policy_year_opening.py:40-41`; updates_leave_desk.py:174-175 | Decides the dates on which this edition is the one that applies. |
| `state` | everywhere (only `published` ever applies) | A draft changes nothing for anybody. |
| `rule_ids` | `_rule_for` pol.py:237-239; publish pol.py:229 | Which kinds of leave the policy controls. |
| `full_time_only` | pol.py:396, 911, 1092; updates_leave_desk.py:379 | Unconfirmed people get no grants, no payroll balance, and cannot get leave approved. |
| `annual_days` | pol.py:121, 171, 350-363, 564, 923; kanban card pol.xml:12 | The yearly grant; also the payroll "annual entitlement" figure. |
| `joiner_proration` | pol.py:352-361 | How much a mid-year joiner gets in the first year. |
| `month_cutoff` | `_half_months` pol.py:142-143 | Which day splits a joining/leaving month into half or whole. |
| `carry_basis`, `carry_cap` | `_carry_limit` pol.py:120; `_carry_start` pol.py:131 | How many unused days move into January. |
| `opening_cap` | pol.py:121, 440; updates_leave_desk.py:428-429 | Ceiling on grant + carry at opening; refuses larger opening balances. |
| `exit_proration` | pol.py:532 | Whether a leaving month is worked out automatically or needs HR's months. |
| `exit_cashout_cap` | pol.py:566 | Most days paid out at exit. |
| `exit_divisor` | pol.py:576-578 | Day rate for exit pay-out / recovery = monthly salary ÷ divisor. |
| `carry_example` | display only | — |
| `workflow_mode` | pol.py:231, 1094 | Email/form mode: every approval needs a manager email + form reference. |
| `workflow_authority_ref` | pol.py:231 only | Required to publish in portal mode; nothing else. |
| `interpretation_notes` | no code reader (written by tools/migrations) | — (display only) |
| `source_effective_date`, `source_reference` | no code reader (`source_reference` searched by `tools/activate_rize_india_leave_20261201.py:24`) | — (display only; `source_reference` is still REQUIRED) |
| `overtime_policy_enabled`, `overtime_monthly_limit`, `overtime_annual_limit` | `pb_hr_workforce/models/overtime_extended.py:17-46` (approval, :64) and `pb_hr_payroll_formula/models/application_payroll_source.py:599-600, 620` (payroll source errors) | When on: overtime needs consent + timesheet evidence, fixed rates 150/200/300%, and is refused above the monthly/yearly hours. |
| `overtime_extended_limit_authority` | constraint pol.py:153-154 only | Required to set the 300-hour limit. |
| `published_by`, `published_at` | display only | — |

- **F71** Rule fields:

| Field | Read at | What it changes for a person |
|---|---|---|
| `category` | pol.py:239, 1009, 1044, 1113, 1122-1150; `_pb_policy_payroll_metrics` pol.py:916-923 | Links the rule to kinds of leave with the same category. |
| `quantity` | pol.py:924 (wellness entitlement for payroll), 1122-1123, 1158 | Cap per year/event on requests (not for annual or maternity). |
| `counting` | pol.py:1099, 1121 | Whether a request counts calendar days or working days. |
| `limit_period` | pol.py:1114-1119 | Whether the cap resets each year or each event. |
| `max_request_days` | pol.py:1100-1101 | Longest single request without an exception. |
| `medical_after_days` | pol.py:1102-1103 | When a medical certificate reference is needed. |
| `event_evidence_required` | pol.py:1109-1110 | HR must verify the event before approval. |
| `review_reason` | pol.py:919-921, 1063-1064, 1096-1097; payroll via `_pb_payroll_classification` | Blocks approval and payroll until an exception is recorded. |
| `source_pages` | no reader | — |
| `pay_treatment`, `paid_fraction`, `pay_funding`, `employer_paid_fraction` | `_pay_classification` pol.py:695-698 → `_pb_payroll_classification` pol.py:1058-1065 → `pb_hr_payroll_formula/models/application_payroll_source.py:454-463`, `pb_attendance_policy/models/clock_payroll.py:350`; also copied onto the kind by `_bind_policy_types` pol.py:330-331 | How much of a leave day is paid by the employer in payroll. |

- **F72** Payroll metrics: `hr.employee._pb_policy_payroll_metrics(date_to)` (pol.py:897-950) feeds payroll source keys
  `leave.annual.entitlement`, `leave.sick.entitlement`, `leave.annual.balance`, `leave.sick.balance`
  (`pb_hr_payroll_formula/models/application_domain_sources.py:73-76, 312-321`). Exit settlement uses `assess_exit`
  through `hr.payroll.period.input` (`pb_hr_payroll_formula/models/payroll_period_input.py:225-238, 340-346`).
  Sheet opening balances: `pb_updates/models/updates_leave.py:286-305` → `post_opening_balance`.

### B.7 Header links "View workflow", "Set up workflow", "Back to Absence Policy Editions"

- **F73** "View workflow" / "Set up workflow": a global `FormController` patch in `pb_lifecycle`
  (`pb_lifecycle/static/src/js/workflow_studio.js:55-115`, template `pb_lifecycle/static/src/xml/workflow_record.xml:3-11`).
  On every saved record it calls `pb.workflow.studio.record_runs(model, id)`; "View workflow" shows when there are runs,
  approvals or **record stages** — the edition qualifies because its form has `widget="statusbar"` on `state`
  (`pb_lifecycle/models/workflow_record_context.py:12-29`); "Set up workflow" shows for workflow designers when the model
  is in `_models()` (any stored, non-transient model with `company_id` the user can read,
  `pb_lifecycle/models/workflow_studio.py:105-117`). Both save the form, then open client tag `pb_workflow_studio`.
  Nothing on the edition model reacts to workflows; these buttons are noise for this screen.
  A client-action rebuild drops them automatically (they live on `FormController`).
- **F74** "Back to Absence Policy Editions": `PayobookBreadcrumbs.returnLabel` →
  `_t("Back to %s", this.previous.name)` (`pb_hub/static/src/js/navigation.js:38-61`); the name is the act_window's
  name "Absence Policy Editions" (pol.xml:61).

### B.8 Security

- **F75** `pb_timeoff/security/policy/ir.model.access.csv:2-9`:

| Model | Group | R W C U |
|---|---|---|
| edition | `base.group_user` | 1 0 0 0 |
| edition | `hr_holidays.group_hr_holidays_manager` | 1 1 1 1 |
| rule | `base.group_user` | 1 0 0 0 |
| rule | Time Off manager | 1 1 1 1 |
| posting | `hr_holidays.group_hr_holidays_user` | 1 0 0 0 |
| posting | Time Off manager | 1 1 1 0 |
| operation (wizard) | Time Off manager | 1 1 1 1 |
| settlement | Time Off manager | 1 0 1 0 |

  Year opening access is declared inside a VIEW file: `pb_timeoff/views/policy_year_opening_views.xml:3` (Time Off manager, full).
- **F76** Record rules `pb_timeoff/security/rize_policy_security.xml`: global company boundary on edition (:2-5),
  rule (:15-18), posting (:28-31), settlement (:32-35) `[('company_id','in',company_ids)]`; `base.group_user` read-only
  `state = published` on editions (:6-10) and `edition_id.state = published` on rules (:19-23); Time Off manager
  `[(1,'=',1)]` on both (:11-14, :24-27). Year opening company rule in the view file (:2). So a non-manager reads
  only published editions of their companies and cannot see drafts.
- **F77** Python gates on top: `_manager` on every create/write/unlink/action of editions, rules, postings,
  employee assignment fields (F51, F63). The settlement model refuses direct create/write/unlink to everyone
  (pol.py:823-836).

### B.9 The other policy screens

- **F78** **Entitlement and Exit Operations** — wizard `pb.leave.policy.operation` (TransientModel, pol.py:1183-1232),
  form pol.xml:50-53, action `action_policy_operations` (pol.xml:66, `target new`), menu under Time Off › Management
  (pol.xml:68, manager). One form, four operations: annual credit (`post_annual_credit`), year-end rollover on 1 January
  (`post_rollover`), reviewed opening balance (`post_opening_balance`), exit assessment (`assess_exit`, result shown as raw
  JSON text in the wizard). Credits/rollovers create and approve real leave allocations.
- **F79** **Entitlement Posting Audit** — `pb.leave.policy.posting` list/form, no create/edit/delete
  (pol.xml:44-49, 62, menu :69, `group_hr_holidays_user`): one permanent row per grant/carry/opening with days, lapsed
  days and the allocation it made. Immutable (pol.py:756-768).
- **F80** **Terminal Leave Settlements** — `pb.leave.policy.settlement` list/form read-only (pol.xml:63-65, menu :70,
  manager): one row per exit where payroll closed the annual balance; stores the original allocation audit and the
  approved assessment as JSON text. Created only by `post_exit_settlement` from payroll (pol.py:589-656, 827-830).
- **F81** **Scheduled annual openings** — `pb.leave.policy.year.opening` (`pb_timeoff/models/policy_year_opening.py:10-121`,
  views `policy_year_opening_views.xml:4-8`, menu seq 82 under Time Off › Management, manager): HR schedules one
  person's January opening (draft → "Authorize January opening" → scheduled); a daily cron
  `cron_policy_year_opening` (:8, `_cron_open_year` :92-121) runs `post_rollover` (if employed before 1 Jan) then
  `post_annual_credit`, else marks "Needs HR review" with the error text; "Retry after resolving records".
- **F82** Reachability in Payobook UI: **none of the four** has a `pb_sidebar` entry, a ⌘K row, a Settings card or a
  button on any Payobook screen (grep for the four action xmlids finds only pol.xml / policy_year_opening_views.xml).
  They are reachable only through the stock Time Off menus (pruned for tenant users per F40 — the pruning mechanism
  itself is **NOT VERIFIED** here) and, for platform admins, not even via F47 (they sit under "Management", not "Configuration").

### B.10 Existing SCSS and recent history

- **F83** `pb_timeoff/static/src/scss/pb_timeoff.scss`: `.pb-policy-form` :249-293 (`.pb-policy-heading` :250-257;
  `.pb-policy-grid` :258-265 `repeat(auto-fit, minmax(280px,1fr))`, 1 column ≤600px; `.pb-policy-panel` :266-284,
  overrides the theme's `.o_inner_group.vu-sec` card skin; `.pb-policy-example` :285-292); `.pb-policy-cards .pb-policy-card-grant` :294-299.
  Loaded via `pb_timeoff/__manifest__.py:77`.
- **F84** `git log --oneline -25 -- pb_timeoff pb_leave_setup` at 4eb26dfac:
  ```
  4eb26dfac Give leave policy fields the full card width on narrow screens
  832271697 Configure service-based leave carry and half-month proration
  27c745a1e Unify complete employee and contract forms in expandable premium workspaces
  8a8af6488 fix(leave): My Leave passes Ask again through the leave-setup override (WF2 P6c hotfix)
  dfdbd0fae feat(timeoff): sent-back time off on the employee home's Needs you (WF2 P6d)
  ece306af7 feat(timeoff): Sent back mark and Ask again for time off (WF2 P6c, D36)
  99848cceb feat(pb_leave_setup): Kinds of leave shows the customer's countries; India state warning (WDGAP S5-F LV1, LV2)
  ab3272707 fix(pb_leave_setup): browser-walk findings - CSS prefix, country on save, HR manager build-up, wording
  8b138cb38 feat(pb_leave_setup): kinds of leave set-up, monthly build-up, ready-made kinds per country
  eed734399 feat(pb_timeoff): balance board ignores days that have run out; own companies' kinds only
  236825748 WDGAP QF3: leave on My Payobook - half days and hours, withdraw, cancel, documents, balance after
  b228170eb WF2 P6a: Repeat for each line reaches time off days and trip costs; line details read again
  78f66f5d0 Vietnamese and Indonesian for WORKFLOW-2 (WF2 P5b)
  3b3ff23e9 Sent back: each area emails the employee itself (D28), time-off card words
  bfa065fc1 Time off: approver told once, employee told once, 'Waiting for approval' everywhere
  a5422594d Let Expenses, Time off and Hiring describe their records to Workflow Studio
  9592d1bd7 feat(time off): Apply for — leave types follow the employee's country
  0769d9230 i18n(filter): Vietnamese for the W7 filter panels (trips, leave queue, corrections, claims)
  3c47b304a fix(filter): W7 search hints and the trips step label as translated getters
  8fdf2cb46 feat(filter): Leave approval queue on the shared filter panel (+ pb_learn anchor, replica)
  7a2deccb4 feat: add policy-backed application payroll and Rize source migration
  94d0843b8 fix(payai): door buttons read in the reader's language, not the screens'
  fdf202e50 feat(tiers): T3b clock in/out, notice board, colleague photos on My Payobook
  b7bcd96f5 feat(theme): show shared required-field popup and focus guidance
  ```
  **A parallel developer is active TODAY** (all 1 Dec 2026, +1100; branch `codex/india-leave-rules-20261201`):
  - `832271697` (07:53): added `carry_basis`, `opening_cap`, `month_cutoff`, `exit_proration`, `carry_example`,
    `_carry_limit`, `_carry_start`, `_half_months` (+97 lines pol.py), the "Annual balance" page with three panels
    (pol.xml +42), the `.pb-policy-*` SCSS (+42), the kanban card, 39 lines of tests, the "Leave policies" button
    (F41), `pb_timeoff` → 19.0.1.14.0 with migration `pb_timeoff/migrations/19.0.1.14.0/post-india-tracker.py`
    (rize only: copies the India edition into a 2027 draft), `pb_leave_setup` → 19.0.1.1.1, and passed
    `employment_start` into rollover from year openings.
  - `acf1750d0` (07:58, not in the path filter): `tools/activate_rize_india_leave_20261201.py` + `docs/handovers/leave/INDIA_LEAVE_TRACKER.md`
    — publishes "Rize India · Annual leave" from 1 Dec 2026 (service carry 8, cap 45, half-month joining AND leaving) and
    closes the prior India edition on 30 Nov.
  - `4eb26dfac` (08:02): `.pb-policy-panel` full card width on narrow screens (+11 SCSS).
  - `27c745a1e` (21 Nov): +9 pol.py / +12 tests / view tweaks. Older ones are WF2/WDGAP leave-request work, not policy.

### B.11 Tests covering policy

- **F85** `pb_timeoff/tests/test_rize_policy.py` — class `TestRizePolicy(TransactionCase)` tagged
  `('post_install','-at_install','pb_leave_policy')` (:10-11), **22 tests** (:14-338), fixture `setUpClass` (:26-…) builds a
  company, a VN edition `POLICY_TEST` from 2030-01-01 in portal mode, annual/wellness/bereavement rules, publishes, an
  employee and leave types; helper `_service_policy()` (:106-112). Notable: `test_joining_and_leaving_cutoff` (:136-143),
  `test_service_carry_opening_and_retry` (:114-123), `test_unknown_joiner_proration_is_not_guessed` (:153).
- **F86** `pb_timeoff/tests/test_policy_year_opening.py` — `TestPolicyYearOpening`, same tag, **2 tests**.
  Also touching policy: `pb_updates/tests/test_updates_p4.py` (19 tests), `test_updates_p4b.py` (10), `test_updflow.py:119-124`;
  `pb_leave_setup/tests/test_starters.py:15` imports `_classification`; `pb_hr_payroll_formula/tests/test_application_payroll_source.py:96-104`,
  `test_payroll_period_input.py:208-225` (mock the policy). Run with `--test-tags /pb_timeoff` (or `:TestRizePolicy`), see F39.

---

## C. Seams for a live "worked example" without saving

- **F87** Joining-year grant — inlined in `post_annual_credit` (pol.py:340-363), maths only:
  ```python
  start, end = date(year,1,1), date(year,12,31)
  days = self.annual_days
  if employment_start > start:
      if joiner_proration == 'daily':      days *= ((end - employment_start).days + 1) / ((end - start).days + 1)
      elif joiner_proration == 'half_month': days *= self._half_months(employment_start, end) / 12
      elif joiner_proration == 'monthly' and employment_start.day == 1: days *= (13 - employment_start.month) / 12
      elif reviewed_days is None or not review_reference: raise UserError('New-joiner proration needs HR-reviewed days and an evidence reference.')
      else: days = float(reviewed_days)
  if not 0 < days <= self.annual_days: raise ValidationError(...)
  ```
  No rounding (fractions go into the allocation). Example with the live India settings (20 days, cutoff 15,
  half_month): joins 20 Mar → `begin = 2.5`, `12 − 2.5 = 9.5` → 20 × 9.5/12 = **15.83 days**; joins 10 Mar → 16.67.
  **Review branches (no number possible):** `review`, and `monthly` when the start is not the 1st of a month.
  Impure parts: `_manager`, `_posting_subject` (published edition, real employee assigned to the family, full-time
  confirmed, annual day-based leave type; advisory lock + `SELECT … FOR UPDATE` on allocations), then posting/allocation writes.
  **No pure helper exists** for the grant figure — extract e.g. `_joiner_days(start_date, year)`.
- **F88** Year-end carry — inlined in `post_rollover` (pol.py:498-505):
  ```python
  remaining = sum(max(0, remaining_leaves of each policy-managed allocation ending 31 Dec))   # real balances
  service_start = self._carry_start(employee, employment_start)
  limit = self._carry_limit(start.year - service_start.year if service_start else 0)        # start = 1 Jan new year
  carried = min(limit, remaining);  lapsed = remaining - carried
  ```
  The PURE parts already exist: `_carry_limit(service_years)` (F55) — only reads the record's own fields, so it works
  on an in-memory `self.new({...})` record built from the unsaved numbers (**NOT VERIFIED by a run**). Example (India):
  14 days left, joined 3 calendar years before the opening year → limit = min(8×3, 45−20) = 24 → carries 14, loses 0;
  with 30 left → carries 24, loses 6. Fixed basis: limit = carry_cap (capped by opening_cap − annual_days when set).
  Impure: `_posting_subject`, pending-leave and cross-year checks, `_get_consumed_leaves`, posting/allocation creation.
- **F89** Exit — `assess_exit` (pol.py:511-580). Months:
  ```python
  start = max(employment_start, date(end.year,1,1))
  complete_months = start.day == 1 and end.day == last day of end's month
  if exit_proration == 'half_month': months = self._half_months(start, end, is_exit=True)
  elif complete_months:              months = end.month - start.month + 1
  elif reviewed_months and review_reference: months = float(reviewed_months)
  else: raise UserError('Partial-month exit proration needs HR-reviewed months and a reference.')
  earned  = months / 12 * annual_days
  carry   = opening.opening_carried_days + sum(this year's carry allocations)      # real records
  taken   = sum(approved leave days this year [since cutover]) + opening.opening_taken_days
  unused  = max(0, earned + carry - taken);  excess = max(0, taken - earned - carry)
  cashout = min(exit_cashout_cap, unused)
  cashout_amount  = salary / exit_divisor * cashout
  recovery_amount = salary / exit_divisor * excess
  ```
  Example (India, half_month, cutoff 15): leaves 12 Aug, in post since before 1 Jan → months = 8 − 0.5 = 7.5 →
  earned 12.5. "9 days unused" in the screen's words maps to `unused` — paid `min(60, 9) = 9` days = gross × 9 / 30.
  **Review branch:** `exit_proration == 'review'` and the exit is not a whole-month span → no automatic number.
  Despite "Read-only" in its docstring, `assess_exit` calls `_manager`, `_posting_subject` (requires a PUBLISHED edition
  and a real assigned employee; takes advisory and row locks), requires policy-managed allocations, and refuses when a
  settlement exists — unusable for a draft. **No pure helper** for months/earned/cash-out — extract e.g.
  `_exit_months(start, end)` and `_exit_money(earned, carry, taken, salary)`.
- **F90** Pure today: `_half_months` (F58), `_carry_limit` (F55), `_compute_carry_example` (F56), `_classification`
  (module function pol.py:42-67, pay share check). Everything else is inlined in posting methods.

---

## D. Gotchas

- **F91** Frozen means frozen for everyone: published editions accept only a non-empty, not-in-the-past `effective_to`
  (pol.py:185-190), even under `sudo()`; rules of a published edition cannot be created/written/deleted (pol.py:700-720).
  The 1 Dec migration had to COPY the edition (post-india-tracker.py:19-28). `fields.Date.today()` is the server's date
  (UTC on the server — **NOT VERIFIED**), so "today" for closing can differ from Sydney's date.
- **F92** Successor workflow trap: `copy()` sets `effective_from = max(today, from) + 1 day` (pol.py:208); pressing
  "Create next edition" twice on the same day hits `unique(code, company, country, effective_from)` → "A policy edition
  already starts on this date." (drafts count). A successor cannot be published until the predecessor's
  `effective_to` is set (overlap check), and that close date must be today or later.
- **F93** `Manrope` (the display font in all three studios) is never loaded in the backend (no `@font-face`; only
  Inter is self-hosted, F17) — headings actually render in Inter.
- **F94** Two different "policy" tests on Kinds of leave: the table chip uses `bool(pb_policy_category)` (ls.py:315)
  while the drawer lock uses `_policy_bound` (any published edition in the company, ls.py:286-296). A kind can show
  "Set by your leave policy" and still be editable, or vice versa across companies.
- **F95** Binding is by category + country only; there is no link from a kind to an edition. Two active day-based
  kinds with category `annual` for one person → payroll balance error "A single reconciled native day-based allocated
  leave type is required." (pol.py:940-942). Two "annual" numbers exist: `edition.annual_days` (used for grants,
  payroll entitlement, exit) and `rule.quantity` of the annual rule (seeded 20, NOT used for annual caps, pol.py:1122).
- **F96** Hard-coded behaviour that ignores the settings: max-request message says "ten working days" whatever
  `max_request_days` is (pol.py:1101); annual ≥ 10 days needs evidence (pol.py:1124); maternity days for IN/VN/ID ignore
  `quantity` (pol.py:1158-1168); paternity male-only, adoption woman-only, childcare SG-citizen; exception authority
  only "HR Head" / "CEO" (pol.py:993); overtime limits must be ≤ 40 / exactly 200 or 300 (pol.py:150-152).
  `counting == 'months'` is counted like working days in approvals (pol.py:1099).
- **F97** Labels and jargon visible today: action/menu "Absence Policy Editions", "Entitlement Posting Audit",
  "Terminal Leave Settlements", "Entitlement and Exit Operations", button "Execute / assess", fields without `string`
  showing auto labels ("Code", "Source Reference", "Full Time Only", "Exit Divisor", "Workflow Mode", "Workflow Authority
  Ref", "Interpretation Notes", "Overtime Monthly Limit", "Quantity", "Counting", "Limit Period", "Max Request Days",
  "Medical After Days", "Event Evidence Required", "Review Reason", "Source Pages", "Pay Treatment", "Paid Fraction",
  "Pay Funding", "Employer Paid Fraction"); error messages using "native", "posting", "edition", "allocation",
  "proration" (e.g. pol.py:392, 399, 572, 781, 941, 946). `carry_example`'s field label "Maximum carry (days)" differs
  from the form's "Maximum carry by service year". Overtime error strings are not wrapped in `_()` (overtime_extended.py:28-45).
- **F98** No translations: none of the policy strings ("Annual grant (days)", "Carry limit", "Joining month",
  "Published policy rules are frozen…", "Absence Policy Editions") nor today's "Leave policies" button are in
  `pb_timeoff/i18n/{vi_VN,id_ID}.po` or `pb_leave_setup/i18n/*.po` (grep count 0). "Set by your leave policy" is translated.
- **F99** Vendor name: no "Odoo" in any user-visible policy string (only `<odoo>` XML roots and the docstring
  "Apply … in the Rize Odoo shell" of a tools script, not user-visible). The new screen must keep it that way (clone S1, F37).
- **F100** Readonly-by-state is in the view AND enforced in `write()` — consistent; `effective_to` is the only field
  left editable on a published edition in both. `month_cutoff` is validated (1–27) only when a half-month method is
  chosen. `annual_days = 0` makes every annual credit fail (`0 < days`, pol.py:362). `opening_cap = 0` means "no limit".
  `source_reference` is required (create fails without it) though nothing reads it.
- **F101** `sudo` / company: `_pb_policy_for_date` reads the assignment with `sudo()` (pol.py:868); `pb_updates` searches
  editions with `sudo()` (updates_leave_desk.py:171); employee policy fields are `groups='hr.group_hr_user'`
  (pol.py:841-847) so a non-HR reader gets an access error on them; editions default `company_id = env.company`;
  `_seed_rize_policy` only works on the database named `rize` (pol.py:249-250).
- **F102** A second, unrelated carry mechanism exists: `hr.leave.type.pb_carry_cap_days`
  (`pb_timeoff/models/leave_rules.py:76`) drives the "carry-forward watch" emails (`pb_timeoff/models/carry_watch.py`),
  and Kinds of leave has its own build-up/most-you-can-hold settings. None of them read the policy edition.
- **F103** The workflow header buttons (F73) and the Payobook breadcrumb (F74) are generic form patches; a client
  action replacement loses both (needs its own Back chip, F32). `menu_policy_year_opening` and `menu_policy_settlements`
  share sequence 82. Year-opening security records live in a views file (policy_year_opening_views.xml:2-3).
- **F104** `assess_exit` result is shown to HR today as raw JSON in the operations wizard (pol.py:1224-1230) — keys
  `bookable_days, earned_days, carried_days, taken_days, cashout_days, cashout_amount, excess_days, recovery_amount,
  gross_salary, divisor, …` (pol.py:573-580).

## Not established

- The mechanism that prunes the stock Time Off menus for tenant users (only the comment at
  `pb_leave_setup/views/leave_setup_actions.xml:5-6` was read).
- Server timezone for `fields.Date.today()` on the live box.
- That `_carry_limit` / `_half_months` run correctly on a `new()` (unsaved) record — expected from the code, not executed.
- The F66 kinds domain was written from the code, not run.
