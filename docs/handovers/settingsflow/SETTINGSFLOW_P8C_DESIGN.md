# SETTINGSFLOW P8c — binding design (judge panel)

Architect review, 2026-12-08. Three independent designs were judged: **A "user-first hand-off"** (the Settings shell
steps aside, a doorway card, the setup's own shell takes the box), **B "risk-first, pb_settings only"** (all three are
plain builders, synthetic `action` props, the outer page's CSS stopped from leaking, no other module touched) and
**C "consistency-first"** (all three are plain builders like P8a/P8b, small `inSettings` branches in the owning
modules, leak stopped in pb_settings). This file is the binding P8c design; it replaces the P8c row of
`SETTINGSFLOW_P8_HANDOVER.md` §2 where they differ. Everything else in that handover (§0 rules, §3 tests, §4 walks,
§5 release, §6 report) still binds, and so do the ledger (SF-R1…R18, SF1…SF79), `AGENTS.md`, the P8a report §10
(builder recipe) and the P8b report §9.

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow`, rebased on
`origin/19.1` at `51cd338c7` (no upstream change to pb_settings, pb_workforce_setup, pb_lifecycle, pb_guided_studio
or pb_hub since P8b). All file:line references below were checked on that tree — do not re-derive them.

**White-label (standing):** the word "Odoo" never appears in a user-visible string (labels, titles, toasts, `.po`
msgstr). Technical identifiers keep their real names. P8c expects **no new user-visible word at all**.

## 0. Verdict

| Criterion (1–10) | A hand-off | B pb_settings only | C consistency-first |
|---|---|---|---|
| Owner intent (in the middle, list shrinks, reuse, no surprise) | 6 | 7 | 9 |
| Regression risk (10 = safest) | 5 | 9 | 7 |
| Testability | 7 | 9 | 8 |
| Consistency with P8a/P8b | 4 | 7 | 9 |
| **Total** | **22** | **32** | **33** |

**Winner: C**, with grafts from B (deterministic key ownership `keys: "own"`, one inner layout at every width,
computed-style proofs, the pinned list of shell modifier rules, the `:scope` fix of the rail-scroll effect, the
refactor proof on live builders) and from A (the Workforce menu's own leave guard, the Settings rail scroll after
return, the one-shot origin hand-back for Workflow Studio, the "never a doorway loop" reasoning used to reject a
doorway).

Why not A: it removes the slim Settings list the owner approved (SF-R18, prototype), adds a doorway card that is one
click away from being the "Open" button the owner banned, and needs a root `t-if/t-else` in the template of EVERY
Settings page, a new kind, a new component, a new server method and new strings. Its real concerns (two lists, CSS
leak, double keyboard handling) are answered below without a hand-off. Two lists are already live: Guided setup
(`pb_blueprint/static/src/xml/blueprint.xml:81`, `nav.pbbp-rail`) has shown its own six-step rail beside the 56 px
Settings icons since P8b, and the prototype draws Formula Studio's own columns beside the icons.

Why not B alone: it leaves two surprises the P8b precedent already fixed elsewhere — Workflow Studio's doors drop the
person on Workflow Studio full screen instead of the Settings step (the SF77 pattern), and a click on another Settings
icon silently throws away unsaved typing in a Workforce step — and its synthetic `action` object is a second way of
handing over start values beside the P8a `props` recipe.

## 1. Decision per builder

### 1.1 Set up Workforce (Workforce › Settings, ref `workforce_workspace/setup`; main ref `workforce_workspace`)
An ordinary P8a **builder** step. The Settings list shrinks to icons (56 px, hover/focus 260 px, "Keep list open"
240 px), the Settings side column goes, a quiet "Full screen" sits top-right. Below the step's question ("How do
shifts and working weeks run?", settings_studio.js:182) one **window-high frame** (`.pbsf-embed--tall`,
`calc(100vh - 150px)`, min 520 px) holds the **real, unchanged SetupStudio**, scrolling inside the frame:
- its top bar (company name, "N of 7 steps done", the administrators' "…" Workforce-menu switch), sticky at the top of
  the frame;
- its own 7-step rail (Required / Optional, with defaults / Finish; dots, ticks, warnings, status lines), 210 px;
- the step itself in the middle, its own footer ("‹ previous", Ctrl Enter hint, the one solid button);
- the "See it on a real person" card **under the step** — the shell's own narrow-window arrangement (its ≤1179 px
  values, `pbgs-side--one`), used inside Settings at every width ≥ 760 px. Below 760 px the shell's own phone layout
  applies unchanged (one column, steps as a sideways strip).

One layout, not a tiered one (C's three-column-at-1440 + W2 gate is dropped): on the five live sites this step is
always inside the Workforce mission, whose canvas is ~1,024 px at 1440 (SF49, the 268 px dock); three columns there
would leave the middle ~260 px.

### 1.2 Attendance connectors (Workforce › Settings, ref `attendance_connectors/attendance_connectors`; main ref
`attendance_connectors`)
The **same builder with a start value**, cloning Hiring › Countries (`setupFocus`, P8a): the same framed SetupStudio,
opened on step 6 "Time clocks" through `props: {startStep: "clocks"}`. This is exactly what its Open did
(`workspace_settings.js:223-225`). The person may still move to any of the seven steps inside the frame. Without
pb_workforce_setup (no live site) the finder finds nothing → `unavailable()` → facts + Open, which opens the
`pb_clock.action_clock_connectors` list as today. Not turned into a P7a list (new scope; no live site needs it).

### 1.3 Workflow Studio (main Settings › Workflows, ref `workflow_studio`)
An ordinary builder in a window-high frame, like Formula Engine and Mapping. The iframe app is whole inside the step
(cards, Create workflow, the editor with Build / Try it out / Review / Activity, its sheets and toasts; its own
`position: fixed` / `100vh` rules resolve against the iframe's own viewport — no SF75 fix needed). pb_lifecycle gets a
small **`inSettings` branch** in the wrapper (the P8a/P8b contract, SF67), NOT a synthetic action: it never writes
`props.action.context` (line 39 is the only crash — the inventory's "throws without an action" is a write, not a
read: lines 19-29 are all optional-chained), opens client screens with Back returning to **the Settings step**, and
hands the open workflow back to the iframe when the person returns.

### 1.4 Rejected options (closed, do not reopen)
Hand-off / hiding the Settings list (A); a doorway card before the studio (A); showing only the studio's middle
(needs a headless SetupStudio = a rewrite); synthetic `action` props (B); three-column inner layout with a width gate
(C); dropping `pbgs--wide` from builder steps (C — it would change the classes of every live builder step; the
give-back below covers it); focus-based key ownership for every builder (C — it changes the keys of all twenty live
P8a/P8b builders and leaves "nothing focused" ambiguous); any change to `pb_guided_studio` (SF-R9, T6).

## 2. Seams (file:line on `51cd338c7`)

### 2.1 pb_settings (19.0.1.19.0 → 19.0.1.20.0)

**`static/src/js/settings_inplace.js`**
1. INPLACE (L92-172): add a `// ---- P8c` block after L171 (the `org` tabs entry), one line each:
   ```js
   workflow_studio: { kind: "builder", embed: "workflow_studio", more: false },
   workforce_workspace: { kind: "builder", embed: "workforce_setup", keys: "own", more: false },
   "workforce_workspace/setup": { kind: "builder", embed: "workforce_setup", keys: "own", more: false },
   attendance_connectors: { kind: "builder", embed: "workforce_setup", props: { startStep: "clocks" }, keys: "own", more: false },
   "attendance_connectors/attendance_connectors": { kind: "builder", embed: "workforce_setup", props: { startStep: "clocks" }, keys: "own", more: false },
   ```
   `keys: "own"` = while this step's screen is mounted, Alt+↑/↓ and Ctrl/Cmd+Enter belong to the screen (2.1.5).
   INPLACE count 59 → 64 (`test_settings_inplace.test_t10`, L330).
2. BUILDERS (L194-228): add
   ```js
   // ---- P8c. The Workforce set-up studio is itself a guided-studio shell: it sits in a window-high frame and the
   // outer page's shell rules are kept away from it (settings_studio.scss, P8c)
   workforce_setup: () => clientAction("pb_workforce_setup_studio", "pbsf-embed--tall pbsf-embed--studio"),
   // Workflow Studio is an iframe app (pb_lifecycle): the frame keeps the iframe's own 600px minimum
   workflow_studio: () => clientAction("pb_workflow_studio", "pbsf-embed--tall pbsf-embed--frame"),
   ```
   Use the tag `pb_workforce_setup_studio` (setup_studio.js:519), NEVER `pb_workforce_setup`: takeover.js:89
   force-maps that old tag, and without pb_workforce_setup it is the old WorkforcePanel.
3. `findBuilder` (L238-246), `SettingsEmbed` (L512-521), `SettingsBuilder` (L529-543), `settings_inplace.xml`:
   **unchanged**. `findBuilder` already passes `embedded: true, inSettings: true` then `spec.props` (so
   `startStep: "clocks"` arrives as a prop). pb_settings imports nothing from pb_workforce_setup or pb_lifecycle.

**`static/src/js/settings_studio.js`**
4. In `setup()` before `useGuidedStudio` (L333): a leave-guard seam for screens shown inside a step:
   ```js
   this.leaveGuards = new Set();
   useSubEnv({ pbSettingsGuard: (fn) => { this.leaveGuards.add(fn); return () => this.leaveGuards.delete(fn); } });
   ```
   and a method `async runLeaveGuards() { for (const g of [...this.leaveGuards]) { if (!(await g())) return false; } return true; }`.
5. `useGuidedStudio({...})` options (L333-354), add:
   ```js
   onLeaveStep: () => (this.leaveGuards.size ? this.runLeaveGuards() : true),
   inactive: () => this.ownKeys,
   ```
   and near `get builderStep()` (L682):
   ```js
   /** P8c: a screen with its own step keys (the Workforce set-up studio) owns Alt+arrows and Ctrl+Enter while mounted. */
   get ownKeys() {
       const spec = this.inplace(this.current);
       return Boolean(spec && spec.keys === "own" && this.studio?.rootEl?.querySelector(".pbsf-embed--studio > .pbim.pbgs"));
   }
   ```
   `inactive` and `onLeaveStep` are existing shell options (guided_studio.js:168 and :67). Why deterministic and not
   focus-based: both shells listen on `window` and the outer root CONTAINS the inner one, so both accept the key; which
   runs first depends on mount order (a step opened later → the Settings listener first; a page reloaded onto the
   remembered step → the inner one first, OWL mounts children first). Without this, Alt+↓ inside the studio moves the
   SETTINGS step and unmounts the studio, and Ctrl+Enter in First time presses Settings' Next instead of "Confirm".
   While the studio is still loading (`.pbgs` not yet in the frame) or failed (SF70), Settings keeps its keys.
6. `setMode` (L503ff → `applyMode` L486-501 calls `this.studio.select(target)` directly, bypassing `go`): make
   `setMode` run `if (this.leaveGuards.size && !(await this.runLeaveGuards())) return;` before switching First time /
   Later on. Grep every other Settings step change (`studio.select(`, `studio.state.step =`) — L498 `initial` is
   page start (nothing mounted yet, fine); Learn's `switchTo` (settings_hub.js:928) and settings_studio.js:874
   already use `go`.
7. Rail-scroll effect L360-374: change L362's selector to
   `":scope > .pbgs-work > .pbgs-steps .pbgs-step.is-cur"` (B). Otherwise, while "Find a setting" hides the current
   outer step, the first match is the nested studio's current step and the outer rail scrolls to nonsense.
8. `get wideStep()` (L677-680), `railClass`, `fullScreen` (L697): **unchanged**. Full screen opens the step's card as
   the old Open did: Set up Workforce → the studio on its own (landing step, "Back to Workforce settings");
   Attendance connectors → `WorkspaceSettings.open` (workspace_settings.js:223-225) → the studio on "Time clocks";
   Workflow Studio → `pb_lifecycle.action_pb_workflow_studio` on its list. Carrying the inner step / open workflow
   into Full screen is out of scope (report it).

**`static/src/scss/settings_studio.scss`**
9. Slim-list blocks L350-387 (`@media (min-width: 1040px)` / `(max-width: 1039px)`): re-anchor every shell-class
   selector as a CHILD chain from the Settings root — `> .pbgs-work`, `&.pbsf--pinned > .pbgs-work`,
   `> .pbgs-work > .pbgs-side`, `&:not(.pbsf--pinned) > .pbgs-work > .pbgs-steps` (with `:hover`, `:focus-within`,
   `:not(:hover):not(:focus-within)` and their inner `.pbgs-step-t, h3, .pbgs-step …`), and in the ≤1039 block
   `> .pbgs-work`, `> .pbgs-work > .pbgs-side`, `> .pbgs-work > .pbgs-steps` (+ its `h3`, `.pbgs-step-t small`,
   `.pbgs-step`, `.pbgs-rail-top`, `.pbgs-fold` inside it). The shell template puts `.pbgs-work` directly under the
   root and `nav.pbgs-steps` / `aside.pbgs-side` directly under it (guided_studio.xml:4, 20-23, 54), and combinators
   add no specificity, so every live Settings page matches exactly the same elements; only a nested shell stops
   matching. Keep the substrings P8a's `test_t3` reads (`.pbgs-side { display: none; }`,
   `grid-template-columns: 56px minmax(0, 1fr);`, `…240px…`, `width: 260px;`, `.pbsf.pbsf--builder` as the first
   selector of each of the two media blocks).
10. Inside the P8b `.pbim.pbgs.pbsf { … }` block (L265-313), after L312, add (every rule starts `.pbsf-embed--`, as
    P8b's test L247-249 requires; no `:has(`, no bare `min(`/`max(` — SF14):
    ```scss
    // P8c: Workflow Studio (an iframe whose inline style asks for 600px): the frame never cuts it
    .pbsf-embed--frame { min-height: 600px; }
    .pbsf-embed--frame > iframe { display: block; }
    // P8c: the Workforce set-up studio is a guided-studio shell inside the Settings shell. The Settings root's shell
    // modifiers (pbgs--index / --notop / --wide: guided_studio.scss:340-362, 446-469) are DESCENDANT rules and reach
    // the inner shell; give back the shell's BASE values (guided_studio.scss:87-117) and use its own narrow-window
    // arrangement (its <=1179px values, side card under the step) at every width from 760px. Below 760px the inner
    // shell's own phone rules apply (these grid/rail rules stop there so they never beat them).
    .pbsf-embed--studio > .pbim.pbgs.pbws { height: 100%; }
    .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work > .pbgs-steps .pbgs-step { padding: 9px 10px; }
    .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work > .pbgs-steps .pbgs-step-t { flex: 0 1 auto; }
    @media (min-width: 760px) {
        .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work { grid-template-columns: 210px minmax(0, 1fr); }
        .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work > .pbgs-steps { top: 72px; max-height: none;
            overflow: visible; margin: 0; padding: 0; }
        .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work > .pbgs-steps .pbgs-step { align-items: flex-start; }
        .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work > .pbgs-steps .pbgs-step small { white-space: normal;
            overflow: visible; text-overflow: clip; }
        .pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work > .pbgs-side { position: static; max-height: none;
            overflow: visible; grid-column: 2; display: grid; grid-template-columns: minmax(0, 1fr); align-items: start; }
    }
    ```
    The values above are the shell's; the proof is computed-style equality with the studio on its own screen (T3c),
    not these literals — if a value differs, restate the own-screen value. Specificity (0,8,0) beats every shell
    modifier rule ((0,4,0)–(0,5,0)) and the shell's own media rules, which is why the grid/rail part must stay inside
    the 760 px query. It touches no colour and no state (`.is-cur`, `.is-done`, `.is-warn` keep the shell's look).

**Tests (pb_settings)**: new `tests/test_settings_p8c.py` (imported in `tests/__init__.py`); amend
`test_settings_inplace.test_t10` (59 → 64) and `test_settings_p8a.py` `_BUILDERS` (+ the five refs; the L72 regex
tolerates `props`/`keys` on the line) and `_SCREEN_FILES` (+ `('pb_lifecycle', 'static/src/js/workflow_studio.js')`
only — **not** setup_studio.js: it contains optional-chained `this.props.updateActionState?.(` (L191, L251), which
P8a's word check would flag; P8c's own test checks that file instead). List every amended test in the report.

### 2.2 pb_workforce_setup (19.0.1.9.0 → 19.0.1.9.1) — additive, everything keyed on `props.inSettings`
11. `static/src/js/setup_studio.js` `initialStep()` (L216-231): first lines
    ```js
    if (this.props.inSettings) {
        // inside a Settings step: never the address, never an action's context (SETTINGSFLOW P8c)
        if (STEP_KEYS.includes(this.props.startStep)) return this.props.startStep;
        let kept = "";
        try { kept = window.sessionStorage.getItem(SETTINGS_STEP_KEY) || ""; } catch { /* private mode */ }
        return STEP_KEYS.includes(kept) ? kept : null;
    }
    ```
    with `const SETTINGS_STEP_KEY = "pbws.settings.step";`. `null` → `landingStep` (L235: first step not done, else
    "Check and go live"), as on its own screen.
12. `useGuidedStudio` `onSelect` (L183): `onSelect: (key) => { this.state.step = key; this.keepSettingsStep(key); }`
    with `keepSettingsStep(key)` writing `SETTINGS_STEP_KEY` (try/catch) only when `this.props.inSettings &&
    !this.props.startStep`. This is the in-Settings twin of the own screen's `?step=` memory: after one of the studio's
    own doors (step_live.js:377, step_weeks.js:351, step_clocks.js:340/344/393/395, step_holidays.js:443,
    step_rules.js:553) and Back, Set up Workforce reopens on the step the person left (closes B's risk 7). Attendance
    connectors always opens on "Time clocks" and never writes the key.
13. After the `useGuidedStudio` call (after L186), when `this.props.inSettings`:
    - `if (this.env.pbSettingsGuard) { const off = this.env.pbSettingsGuard(() => this.runGuards()); onWillUnmount(off); }`
      — a click on another Settings icon, a First time / Later on switch, Learn's `switchTo` and First time Next/Back
      now run the studio's own step guards first; a refused save keeps the person on the step with its own sentence.
    - `if (this.env.pbWorkforce) { const guard = () => this.runGuards(); this.env.pbWorkforce.guard = guard;
      onWillUnmount(() => { if (this.env.pbWorkforce?.guard === guard) this.env.pbWorkforce.guard = null; }); }`
      — the Workforce mission's grouped menu runs it before switching lens (precedent: ceilings.js:32-34,
      workspace.js:105-117; provider workspace.js:241). If the env is absent inside the Settings lens, nothing
      happens — record which it is in W3.
14. `static/src/xml/setup_studio.xml:20`: `<b t-if="!props.inSettings">Workforce setup</b>` (the step title already
    names it; P8b hid Mapping's wordmark the same way). Nothing else in the template changes. The back chip (L17)
    needs no change: `hubBack(this.props)` (L79) is `fromStack` without an action, and SettingsEmbed's empty
    breadcrumbs hide it (SF61); because the `back` slot is filled the shell draws no fallback Back button.
15. Already safe, do not touch: `updateActionState?.` (L191, L251; guided_studio.js:79), no `setDisplayName`,
    `useSetupAction` registering a `beforeLeave` that returns true (harmless second registration), takeover.js
    (all redirects and the old-tag mapping stay), `pb_settings_embed` (no registration needed: BUILDERS finds it).

### 2.3 pb_lifecycle (19.0.1.22.1 → 19.0.1.22.2) — additive, keyed on `props.inSettings`
16. `static/src/js/workflow_studio.js` setup (L16-30):
    - when `this.props.inSettings`, read once `sessionStorage["pbsf.wfs.origin"]` (try/catch; remove it at once;
      JSON `{origin, at}`; use it only when `Date.now() - at < 10 * 60 * 1000`) and use it as `origin` (+ `workflow:
      origin.workflow`) in the iframe query — the same two values the own screen's back context carries (L43);
    - when `this.props.inSettings`, `q.set("settings", "1")` (hero hidden, 2.3.18; also a new URL, so the browser
      fetches the new index.html and app.js inside Settings). Opened on its own the query and `src` are byte-identical
      (`v` stays `wf2-p6e`).
17. `receive` (L31-46): before L39, `if (this.props.inSettings || !this.props.action) { … }` branch for a client
    action with an origin: store `{origin, at: Date.now()}` in `pbsf.wfs.origin` (try/catch), then
    `return openHub(this.action, {tag: action.tag, context: action.context || {}, clearBreadcrumbs: false});` — NO
    `back` and NO write to `props.action`. With no `back`, the target's HubBackChip is `fromStack` and names the
    Settings crumb; Back restores the Settings page on the remembered category (main page: localStorage
    `pbst.cat.v1`, settings_hub.js:65/522) and the remounted wrapper picks up the stored origin (same workflow,
    selected step, view, tab). Why not openHub's `back`: inside Settings the current controller is the Settings page,
    so `restoreSource` is false (pb_hub/static/src/js/hub_nav.js:108-111) and Back would open Workflow Studio on its
    own — the SF77 pattern. Act_window doors (L45 `doAction`) are unchanged (Back returns to the step, the iframe
    restarts on its list). The own-screen branch (L36-44) is untouched. Never infer an origin from the last workflow
    opened — write it only from the message's origin (L37-38 comment).
18. Hero: `static/workflow/app.js` — near the top, `const IN_SETTINGS = new URLSearchParams(location.search).get('settings') === '1';`
    and in `home()` (L30) replace the first `<div>…eyebrow…h1…p…</div>` of `.pagehead` with `<div></div>` when
    `IN_SETTINGS` (keeps `justify-content: space-between`, so Create workflow stays right-aligned). The step's question
    already says what the hero said; no other page (Activity's "Workflow activity" heading included) changes; no
    style.css change. In `static/workflow/index.html` bump ONLY `app.js?v=wf2-p6b` → `app.js?v=sf-p8c`. If T13 shows
    the own screen changed in any way, drop 2.3.18 entirely and report it as a deviation (nothing else depends on it).
19. Template L15: **unchanged** (the 600 px minimum is answered host-side, 2.1.10; P8b deviation 1 precedent).

### 2.4 Untouched (T1/T6)
`pb_guided_studio` entirely (stays 19.0.1.9.0); `pb_workforce_workspace`; `pb_clock`; `pb_hub`;
`workspace_settings.js` (its `open()` L219-227 is the Full screen and fallback path); `takeover.js`.

## 3. What is hidden inside Settings, what still shows

| Step | Hidden | Still shows | Behind Full screen |
|---|---|---|---|
| Set up Workforce | its back chip (empty trail, automatic); the bold "Workforce setup" in its crumb (2.2.14) | top bar with company name, progress, "…" Workforce-menu switch; the 7-step rail; every step; its footer and Confirm; the person card (under the step); toasts, dialogs, drawers, step 3's bulk bar | nothing |
| Attendance connectors | same | same, opened on "Time clocks" | nothing |
| Workflow Studio | the home page's eyebrow / title / line ("Make work flow…", 2.3.18) | everything else of the app, Create workflow and search included | nothing |

## 4. Navigation

- **Into the step**: a Settings rail click (or First time Next) mounts the screen inside the step; the list goes slim.
- **Inside the Workforce studio**: its own rail clicks, footer Back / Next / Confirm, Alt+↑/↓ and Ctrl/Cmd+Enter
  (owned by the studio while mounted, 2.1.5), `api.go` doors between steps — every move runs its own guards, scrolls
  the INNER root (the frame) to the top and focuses the step's h1. The Settings page does not scroll. No browser
  history entry (no address writes, as for Guided setup, SF76).
- **Out of the step, staying in Settings** (another icon, First time Next/Back, First time / Later on switch, Learn's
  `switchTo`): the studio's guards run first (2.1.4-6, 2.2.13); a refused save stays with its own sentence. Then the
  step's facts and First time marks are re-read (SF64, settings_studio.js:337-347 already covers BUILDER_KINDS) —
  e.g. "Shifts" +1, Set up Workforce turns Done once a shift exists or the roster is published (SF-R17).
- **Leaving Settings entirely** through the Workforce mission's grouped menu: the guard runs where `env.pbWorkforce`
  exists (2.2.13). Through the classic menu, breadcrumbs or the app switcher: unsaved typing is lost exactly as on the
  studio's own screen today — report it, do not widen.
- **The studio's own doors** (advanced rules, holiday calendars, clock lens, attendance settings, schedule): leave
  Settings as on its own screen; Back returns to Workforce › Settings on the same Settings step (sessionStorage
  `pbst.ws.workforce.step`) and the studio reopens on the step the person left (2.2.12), Attendance connectors on
  "Time clocks".
- **Workflow Studio's doors**: a client screen with an origin → Back returns to the Settings step and the iframe
  reopens on the same workflow (2.3.17); a record/list (act_window) → Back returns to the step, the iframe restarts on
  its list (unchanged). Keys inside the iframe never reach the page (no `keys: "own"` needed).
- **Reload**: lands on the remembered Settings step; the Workforce studio on its remembered step or landing step.
- **Full screen**: the card's own screen as the old Open did (2.1.8).
- **First time** (Set up Workforce is a needed-first step): the Settings footer "Back / Next: …" sits under the frame,
  the studio's own footer inside it — the accepted Guided setup precedent (P8b W4); told apart by wording and the
  frame border.

## 5. Tests (numbered; T1–T7 map onto handover §3, T8+ are P8c's)

Suites before/after: `-u pb_settings,pb_workforce_setup,pb_lifecycle --test-enable --test-tags
/pb_settings,/pb_workforce_setup,/pb_lifecycle` on copies of `sf_p8b_base`. Before = `51cd338c7`'s three modules via
`git archive` in a folder ahead of the worktree (P8a method); after = this branch in the real layout. Report the
failing-name diff — no new failing name. Grep the three modules' tests for pinned versions / `wf2-p6b` before
bumping (SF40).

- **T1 own screens unchanged.** Static: every P8c addition in setup_studio.js/.xml and workflow_studio.js sits behind
  `props.inSettings` (or `!this.props.action` in `receive`); `initialStep`'s old body is byte-identical after the new
  branch. Run time, before port vs after port, same DB: SetupStudio opened (a) from its action, (b) via the old tag
  `pb_workforce_setup`, (c) with `pb_wfs_step: "clocks"` from the old door, (d) reloaded on `?step=weeks` — the
  `.pbgs-top` outerHTML hash, page name and address identical, `?step=` survives the reload; WorkflowStudio opened
  as a client action — iframe `src` identical (no `settings` param, `v=wf2-p6e`), and a client door from it still
  carries `back: Workflow Studio` and returns to Workflow Studio on its own.
- **T2 no address / title writes inside Settings.** Spy on `history.pushState/replaceState`, `router.pushState`,
  the action service's `updateActionState` and `document.title` while: opening the three steps; clicking all 7
  Workforce steps; Next / Confirm; saving a shift + Undo; opening and closing a drawer and a dialog; the "…" menu;
  creating / renaming a workflow in the iframe. Expect 0 calls, no `step=` in the address. Static (P8c test): in
  setup_studio.js every `updateActionState` is `?.(`; `initialStep` returns before `router.current` when inSettings.
- **T3 slim list and nested isolation.** (a) Static: the five INPLACE lines exact; BUILDERS names
  `"pb_workforce_setup_studio"` and `"pb_workflow_studio"` (never `"pb_workforce_setup"` alone); no import of
  `@pb_workforce_setup` / `@pb_lifecycle`; every selector in the two slim-list media blocks that names `.pbgs-work`,
  `.pbgs-steps` or `.pbgs-side` is preceded by `> `; the `.pbsf-embed--studio` block and its `(min-width: 760px)`
  query exist; P8a test_t3 and P8b test_t3 still pass unchanged. (b) Run time: on all three steps `pbsf--builder` is
  on, pin/unpin persists, Settings side hidden. (c) **Computed-style equality**: inner studio inside Workforce ›
  Settings at 1440×900 (list slim) and at 1280 pinned vs the studio on its own screen at a 1100×900 window: inner
  `.pbgs-work` first column 210 px; `nav.pbgs-steps` position sticky, top 72px, max-height none, overflow visible,
  width 210; `.pbgs-step` padding 9px 10px, align-items flex-start; `.pbgs-step small` white-space normal;
  `.pbgs-step-t` flex `0 1 auto`; `.pbgs-side` static, grid-column 2, one column, visible; the inner rail does NOT
  widen on hover. At 700 px: inner = own screen at 700 px (strip). (d) **Refactor proof**: Formula Engine (main),
  Insurance & Tax (Payroll page), Integrations (tabs) at 1280 / 1039 / 700, before vs after: grid columns, list width,
  side display, hover width (260) and pinned width equal.
- **T4 readers and fallbacks.** A plain user: no Workforce steps, no Workflow Studio step (gates unchanged:
  `hr_attendance.group_hr_attendance_officer`, takeover.js:62; designer/system, workflow_studio.js:117-123). An
  attendance officer who is not a manager: the studio's own read-only line inside the frame. A forced broken screen
  (`registry.category("pb_settings_embed").add("workforce_setup", {Component: Broken}, {force: true})`, and the same
  for `workflow_studio`): SF70 sentence + "Open it full screen", page keeps working, Settings keys active again on that
  step. `registry.category("actions").remove("pb_workforce_setup_studio")` before opening: facts + Open; Attendance
  connectors' Open → the `pb_clock.action_clock_connectors` list.
- **T5 Workflow Studio.** (a) Mounted inside Settings with no `action`: no throw, no console error. (b) From the
  frame: `frame.contentWindow.eval("parent.postMessage({type:'pb.workflow.open', action:{type:'ir.actions.client',
  tag:'pb_approval_matrix'}, origin:{workflow:<id>, selected:'<step>', view:'journey', tab:'build'}}, location.origin)")`
  → no TypeError; the target's back chip names the Settings crumb; Back → Settings › Workflow Studio; the iframe `src`
  carries that origin; `pbsf.wfs.origin` is gone. (c) A stored origin older than 10 minutes is ignored (and removed).
  (d) An act_window message → opens on top, Back → the step, iframe on its list. (e) Static: no
  `props.action.context =` reachable when `inSettings`.
- **T6 shell untouched.** pb_guided_studio files contain no `pbsf`, `inSettings`, `ownKeys`, `pbSettingsGuard`;
  version 19.0.1.9.0. Run time hashes before/after: Add employee 9,721 chars, Leave policies 18,302, Workforce setup
  29,298 (own screen). **T6b**: parse guided_studio.scss for `&.pbgs--(index|wide|notop)[^{]*\.pbgs-` rules and assert
  the set of target classes equals {steps, rail-top, step, step small, step-t, side, work}; a new one fails with
  "check the Workforce set-up studio inside Settings (SETTINGSFLOW P8c)".
- **T7 strings.** No new `_t(` or template text in pb_settings / pb_workforce_setup / pb_lifecycle versus
  `51cd338c7` (if one appears after all: `.pot` + `vi_VN.po` append-only with `#. odoo-javascript`, SF57; no "Odoo";
  `PoFileReader` parse clean).
- **T8 keys.** Focus inside the frame on step 1 (and nothing focused, body): Alt+↓ → inner "Working weeks", Settings
  step and address unchanged. Step 4 with rules editable, First time mode: Ctrl+Enter presses "These rules are right.
  Confirm" once, not Settings' Next. Formula Engine: Alt+↓ still moves the Settings step (unchanged). A reload landing
  directly on the Workforce step (children mount first): same results. Static: `inactive: () => this.ownKeys` and
  `keys: "own"` on exactly the four Workforce refs (never on `workflow_studio`); a static check that every INPLACE line
  with `embed: "workforce_setup"` carries `keys: "own"`.
- **T9 guards.** Edit a rule on step 4 without confirming, then (a) click another Settings icon, (b) switch First time
  / Later on, (c) call Learn's `switchTo` → the inner guard runs: saved and moved, or refused and the person stays
  with the studio's sentence. With no Workforce step open, a Settings move is as fast as before (no guard registered).
  Grouped Workforce menu: switching lens from the Settings lens runs the guard (or record that `env.pbWorkforce` is
  absent there).
- **T10 start step and memory.** Attendance connectors opens on "Time clocks" (step 6 current, all 7 on the rail),
  every time. Set up Workforce first time opens on the landing step; move to "Holidays", leave the step, come back →
  "Holidays"; open a studio door (step 4 "advanced rules"), Back → Settings step, studio on step 4. A stray `?step=`
  in the address never wins inside Settings.
- **T11 rail scroll.** "Find a setting" text that hides the current Settings step while the Workforce step is open:
  the outer rail does not jump (selector uses `:scope >`).
- **T12 Full screen.** Each of the three opens its card exactly as the old Open (Set up Workforce → studio on its
  own with "Back to Workforce settings"; Attendance connectors → studio on clocks; Workflow Studio → its list); Back
  returns to the step.
- **T13 Workflow hero.** Inside Settings the home page shows no eyebrow / h1 / line, Create workflow right-aligned;
  on its own screen the home page is byte-identical (`document.querySelector('.pagehead').outerHTML` hash in the
  iframe, before/after); Activity's heading unchanged in both.

## 6. Walks (local `sf_p8c_ui` = `sf_p8b_ui` + this branch; then `ops/claude_clone.sh up
pb_settings,pb_workforce_setup,pb_lifecycle`, SF51/SF52; headless shell over CDP when the DevTools browser is held,
SF28/SF78; one fresh target per script, SF6; delete every screenshot)

- **W1** Set up Workforce: add the shift "Walk shift P8c" on step 1 (toast with Undo inside the frame; Undo; add
  again); move to "Working weeks" through the frame's rail; leave the step → "Shifts" +1 and the First time mark
  updates where SF-R17 applies. Attendance connectors: lands on "Time clocks"; start a connection or show its pairing
  card (draw only if no PC connector can be paired locally); leave → "Connected clocks" re-read. Workflow Studio:
  create or rename a draft inside the iframe ("Saved"); open a step whose door opens a client screen; Back → the same
  workflow and step; leave the step → "Live workflows" / drafts facts move.
- **W2** Widths 1440×900 (dock open and collapsed), 1280, 1180, 1179, 1040, 1039, 760, 759, 700, 390; slim and
  pinned: no sideways scroll (page, frame, inner root); report the inner middle width — floor **≥ 440 px at 1440,
  dock open, list slim** (if under: report, do not add a tiered layout); hover / focus / pin / reload work; step 3's
  bulk bar stays inside the frame with the toast above it; drawers and confirm dialogs cover the window and Esc closes
  them; the Workflow frame is ≥ 600 px high at 1280×700 with no inner cut-off.
- **W3** Inside the Workforce mission: its own rail, dock and ⌘K work with the studio open; the "…" Workforce-menu
  switch works inside (the mission rail updates on the next visit, as on its own screen); a studio door leaves and Back
  lands on the step with the studio on the step left; record whether `env.pbWorkforce` exists in the Settings lens.
- **W4** First time on Workforce (delete `pb_settings.live.workforce` through the ORM, SF31/SF36): Set up Workforce
  draws in the frame with the Settings footer under it; finish a shift; Settings Next runs the guard and goes to the
  next needed step; the step shows Done.
- **W5** Contrast ≥ 4.5:1 and a visible focus ring: Full screen, both rails (current, done, warn, todo), the inner
  crumb without its title; compare inner buttons/inputs with the own screen using P8b's `__diff2` (SF79's input-colour
  rule reaches the studio's inputs: #1B1733 vs #1E1B2E — confirm negligible).
- **W6** Vietnamese: inner step titles, "Toàn màn hình", the Workflow home page inside Settings.
- **W7** Console clean (only the local copy's known noise, SF6).

## 7. Risks (and the answer)

1. **CSS bleed, shell in a shell** (highest). Sources: the Settings root's `pbgs--index`, `pbgs--notop`,
   `pbgs--wide` descendant rules and P8a's slim-list rules. Answer: child-combinator scoping at the source (2.1.9) +
   the give-back block (2.1.10); proof by computed styles (T3c/d), not by eye; T6b trips on any future shell modifier.
2. **Rescoping live P8a CSS.** Equivalence rests on the shell template's fixed nesting; proven by T3d on three live
   builder/tab steps at three widths before release.
3. **Keyboard double handling** — answered deterministically by `keys: "own"` + mounted check (2.1.5), tested in both
   mount orders (T8).
4. **Unsaved inner work** — answered for every Settings move (2.1.4-6, 2.2.13); classic-menu / breadcrumb exits stay
   as on the own screen (report).
5. **Width in the Workforce mission** — one narrow arrangement; W2 floor 440 px; pinned list at 1280 leaves ~290 px
   (the person's own choice; report it).
6. **Scrolling twice** — the frame scrolls inside the page (P8b tall-frame precedent); the page is scrolled once to see
   the studio's footer on short windows.
7. **Fixed layers** — toasts, scrims, drawers are `position: fixed` and cover the window; only an ancestor transform
   traps them (`.pbgs-step-in` rise, 0.22 s, no fill-mode) — W2 checks a toast fired during the first 0.3 s. Inner
   and Settings toasts share the bottom-centre spot (rare).
8. **Two studios** — the Workforce and Attendance steps mount independent studios (state is re-read from the server
   on each mount; one `load()` RPC per visit).
9. **Workflow origin hand-back** — one-shot, 10-minute freshness, written only from the message's origin; stale or
   foreign values are ignored (T5c).
10. **iframe static cache** — only app.js's key is bumped and only the Settings URL is new; a stale app.js inside
    Settings would just show the hero (harmless). The own screen keeps `v=wf2-p6e` and its old files.
11. **Learn grounding** — `pb_learn/static/src/journey/library.js:50` and `coach/guide_panel.js:69` key on the
    action tag / xmlid (SF12): inside Settings the helper sees the Settings page, not "Workforce setup" / "Workflow
    Studio". List the lessons anchored on `pb_workforce_setup_studio`, `pb_workforce_setup`, `pb_workflow_studio`
    or their xmlids, and any `data-card` anchor on these three cards, for the Learn catch-up; do not edit pb_learn
    (SF8/SF11).
12. **Release** — normal tier, three modules on five DBs: `WHO="Opus SETTINGSFLOW P8c" tools/release.sh normal
    "pb_settings,pb_workforce_setup,pb_lifecycle" "pb_settings,pb_workforce_setup,pb_lifecycle"`, Sydney hours only,
    PENDING row on `19.1` first; read `/opt/deploy-notes.md` and the deployment log for Codex rows in these modules
    (pb_lifecycle in particular, SF11); wait out the storage tidy-up lock (SF66); verify versions, byte-identical
    trees, clean log, and a look-only check on payobook.com (QA login) of Workforce › Settings (both steps) and main ›
    Workflow Studio (main is only drawn there if the reader has the designer role — otherwise report it as not
    reachable for that login).

## 8. Report extras (P8c report, `SETTINGSFLOW_P8C_REPORT.md`)
- Every Settings step that still has an Open button, scripted: every step ref with no INPLACE / INLINE entry.
  Expected: "Original application settings", the platform-only links, the main `hiring` category (P8a deviation 7).
- The Learn list of risk 11.
- Ledger: **SF80** a nested guided-studio shell inside a Settings step — what leaks (index / notop / wide + slim
  rules), the child-combinator + give-back answer, the T6b tripwire; **SF81** `keys: "own"` and why mount order makes
  focus-based ownership unreliable; **SF82** Workflow Studio's in-Settings door: no `back`, one-shot origin
  hand-back (`pbsf.wfs.origin`), and the Workforce studio's in-Settings step memory (`pbws.settings.step`).
- Deviations to state: none expected beyond this design; if 2.3.18 is dropped, say so; if the W2 floor fails, say so
  with the measured widths.
