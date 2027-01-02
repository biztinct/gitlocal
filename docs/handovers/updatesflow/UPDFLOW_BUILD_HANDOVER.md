# UPDFLOW — build handover

**For:** the Codex build session. **From:** the architect session, 2026-11-29. **Base:** `origin/19.1` at `5b42f9063` or later.
**Read first, in this order:** `UPDFLOW_LEDGER.md` → `UPDFLOW_DESIGN.md` → `docs/design/updates-flow-poc.html` (open it,
walk all five jobs, both "arrive from" buttons, and the "my own headings" upload) → `UPDFLOW_FACTS.md` → this file.

Facts are cited **F§x** = `UPDFLOW_FACTS.md` section x, verified with file:line at `5b42f9063`; **do not re-derive
them**. If a line has drifted, search the identifier. In the facts, `desk.js` / `desk.xml` / `desk.scss` / `review.js` /
`ytd.js` / `ytd.xml` are the `pb_updates/static/src/…/updates_*` files, `nh.*` the `pb_new_hire` studio files.

---

## 0. Before you write code

1. Worktree: `git worktree add ../gitlocal-worktrees/updflow -b updflow origin/19.1` (never the main checkout — UF1).
2. Copy the pack into the worktree (`docs/handovers/updatesflow/*`, `docs/design/updates-flow-poc.html`) and commit it
   first: `UPDFLOW docs: design pack`.
3. Record a **test baseline** (counts + named failures) for `pb_updates`, `pb_records`, `pb_new_hire` before changing
   anything (F§N1, F§N2; the exact command line is NOT VERIFIED there — take it from the last UPDATES phase's harness
   or `tools/`, and write the command you used into the report).
4. Open today's flow in a browser on a local database and walk all four kinds once, with a Payobook sheet and with a
   file of your own headings. You are about to move every one of those behaviours; know them first.
5. Resolve the three NOT VERIFIED items that shape the shell (and write the answers in the report):
   what font the studio's headings really render in (F§J3.4); what a back chip resolves to inside the hub lens (F§J6);
   whether the Many-at-once context survives a browser reload (F§E1).

## 1. Scope

The "New update" flow of People › Updates becomes five steps on a left rail (DESIGN §2–§9), with a small tidy of the
Updates home (DESIGN §13). Modules touched: **`pb_updates`** (almost everything) and **`pb_new_hire`** (the Many-at-once
patch only).

| Phase | Delivers |
|---|---|
| **P1** | The shell (top bar, rail, stage, nav), step 1 "What to update", step 2 "Your sheet" with the live preview, the read-only `sheet_headings` server method, the `new` job, Many-at-once landing. Steps 3–5 still render their old bodies inside the new shell (old step bar gone). |
| **P2** | Step 3 "Match columns" (problems first, fold) and step 4 "Review changes" surround (pills, popover, compact switch, shell-owned nav). Switch starts on for job `new`. |
| **P3** | Step 5 "Apply" (one "What will happen" list, compact "When it starts", one reassurance line), Done, the home tidy, draft carries the job. |
| **P4** | vi/id sweep, lessons check, browser walks at every width in both shells, release ×5, report. |

### Binding non-goals (do not build, do not "improve")

- N1 No change to what any sheet contains, or to `read_columns`, `review`, `recheck`, `judge_joiners`, `apply`, the
  approval lanes, scheduling, undo, cancel, drafts' server side, or any pay-run code. The **only** new server code is
  the read-only `sheet_headings` (§3.4).
- N2 No change inside the review grid: `pb_updates.UpdRow`, `UpdFixRow`, `UpdPersonFinder`, `table.pbu-grid`, cell
  classes, `data-cell`, paging, the column toggle (F§H4). Not their markup, not their styles.
- N3 No rename or removal of anything in the outside contract (F§A4): the action tag `pb_updates_desk`, the class
  `PbUpdatesDesk`, `loadHome`, `newUpdate`, `openJoinerSheet`, `canHire`, `state.joinerSheet`, `go`, `setKind`, the
  root class `.pbu-root`, the exports of `updates_desk.js` and `updates_review.js`.
- N4 No fifth server kind. `new` is a front-end job over kind `lasting` (F§F2).
- N5 No new draft step key; drafts keep `match | review | apply` (F§F3).
- N6 No dependency from `pb_updates` on `pb_new_hire` (F§J3.1). Clone the shell's styles under `pbu-fl-`; do not
  import the studio's classes.
- N7 No real people's names fetched for the preview; no new data on the Updates home.
- N8 The year-to-date view (`YtdView`), `monthonly`, `payrun_oneoff`, `payrun_since` screens: untouched. `desk.scss`
  is shared with those patches (F§A1) — delete a rule only after grepping all five template files for its class.
- N9 No coach anchors (`data-coach`) in this build: that would pull `pb_learn` into the release (F§O).
- N10 "Odoo" never appears in any user-visible string, **nor on any line of `updates_desk.xml` or in
  `updates_desk.js` / `updates_review.js` (comments included — tests read the files, F§N3)**. Apply the same to the
  new files and extend those tests to cover them (T-21).

## 2. The problem being fixed

DESIGN §1. In code terms: the START view (`desk.xml:380–578`) holds the kind cards, the attendance link, three
per-kind option blocks, the topics, the new-employee fold, the download and the drop zone in one section; the
new-employee sheet is reachable only through `t-if="isLasting and canHire"` + a fold (F§D1); the stepper is a
horizontal `pb_updates.Steps`; coming Back to Start shows an empty drop zone although the file is still held (F§C4).

## 3. Architecture

### 3.1 Files

| File | Change |
|---|---|
| `pb_updates/static/src/xml/updates_flow.xml` | **new** — templates `pb_updates.Flow` (shell), `pb_updates.FlowRail`, `pb_updates.JobTiles` (shared with the home), `pb_updates.FlowJob`, `pb_updates.FlowSheet`, `pb_updates.SheetPreview`, `pb_updates.FlowMatch`, `pb_updates.MatchRow`, `pb_updates.FlowApply`, `pb_updates.FlowDone`, `pb_updates.WillRow` |
| `pb_updates/static/src/js/updates_flow.js` | **new** — `patch(PbUpdatesDesk.prototype, {…})` with everything in §3.2–§3.9 (use `patch`, not `Object.assign`: there are getters). Loaded after `updates_desk.js` and **before** `updates_ytd.js` in the bundle |
| `pb_updates/static/src/scss/updates_flow.scss` | **new** — every rule nested under `.pbim.pbu-root`, classes prefixed `pbu-fl-`, states `is-…` (UF8, G7) |
| `pb_updates/static/src/xml/updates_desk.xml` | root: the five flow views render `pb_updates.Flow`; START / MATCH / APPLY / DONE sections and `pb_updates.Steps` are removed once their replacement is live (P1: START + Steps; P2: MATCH; P3: APPLY, DONE); HOME tiles swapped in P3; `UpdReview` template surround edited in P2 |
| `pb_updates/static/src/js/updates_desk.js` | small seams only: `state` additions, `newUpdate`, `go`, `resetFlow`, `takeFile` split, `toReview` hook, `draftChoices`/`continueDraft` job, `openJoinerSheet` shim |
| `pb_updates/static/src/js/updates_review.js` | `static props` + `bar`; export `continueLabel`; surround getters only (legend/hint popover state) |
| `pb_updates/static/src/scss/updates_desk.scss` | remove rules that end unused (N8); nothing else |
| `pb_updates/models/updates_headings.py` (+ `models/__init__.py`) | **new** — `sheet_headings` (§3.4) |
| `pb_updates/__manifest__.py` | add the three assets to the bundle by hand, bump the version (F§A2, risk 20) |
| `pb_updates/tests/test_updflow.py` | **new** — §7 |
| `pb_updates/i18n/vi_VN.po`, `id_ID.po` | new msgids (§6) |
| `pb_new_hire/static/src/js/hiring_patch.js` | the Many-at-once patch (§3.7); bump `pb_new_hire` version; its `.pot` only if a string is added there |

### 3.2 State and views

Add to `state` (`desk.js:111–173`):

```js
job: "",                     // "" | new | change | oneoff | leave | ytd   (front end only)
cameFrom: "",                // "" | "newhire"  → back chip label and Close target
heads: { key: "", busy: false, list: [], total: 0, people: 0, approx: false, error: "" },   // §3.4
switchAsk: "",               // job the person is about to switch to (inline strip), "" = none
matchFold: false,            // step 3: is "matched for you" open
newOptOut: false,            // person switched "add new employees" off themselves (§3.6)
```

- Views: add **`job`** (step 1). Step 2 stays the view **`start`** (it is also the loading screen for `takeFile` and
  `continueDraft`, F§C5, F§F4 — that now shows as the drop card's "reading" state). `match`, `review`, `apply`,
  `done`, `home`, `ytd` unchanged.
- `const RAIL = ["job", "start", "match", "review", "apply"]`. Keep `STEPS`, `stepState`, `stepLabels` until
  `pb_updates.Steps` is deleted, then delete them together.
- `JOB_KIND = { new: "lasting", change: "lasting", oneoff: "oneoff", leave: "leave", ytd: "ytd" }`;
  `jobOfKind(kind)` = `oneoff|leave|ytd` → same, `lasting` → `change`.
- **`newUpdate(arg)`** — keep the name (N3). `typeof arg !== "string"` (the bare-bound MouseEvent, F§A7) or `""` →
  `resetFlow(); state.job = ""; go("job")`. A job key → `startJob(arg)`. `"lasting"` (old callers, an un-updated
  `pb_new_hire`) → `startJob("change")`. Never bind it bare again; home's button is `() => this.newUpdate()`.
- **`startJob(job, opts = {})`** → `resetFlow(); setJob(job); state.cameFrom = opts.from || ""; go("start")`.
- **`setJob(job)`** → refuses a job whose tile is unavailable (DESIGN §5 table; getter `jobState(job)` →
  `{ off: bool, why: str, icon, checkOnly: bool, tip: str }` built from `canHire`, `oneoffInfo.available`,
  `leaveInfo.available`, `ytdInfo.available`, `mayLeave`, `ytdInfo.may_send`, `canWrite`); sets `state.job`; calls
  the existing `setKind(JOB_KIND[job])`; for `new`, loads `joiner_sheet_schemes` once into
  `state.joinerSheet.schemes` (what `openJoinerSheet` does on first open, F§D1).
- **`pickJob(job)`** (tile click): same job → `go("start")`. Different job and no file read → `setJob`, then after
  220 ms `go("start")` (clear the timer in `onWillUnmount`). Different job and a file read → `state.switchAsk = job`
  (strip, DESIGN §4.2); `confirmSwitch()` = flush the draft save (as `close()` does, `desk.js:772–785`), `resetFlow()`,
  `setJob`, toast "Kept as a draft. Continue it any time.", auto-advance; `keepJob()` clears `switchAsk`.
- `resetFlow()` additionally clears `switchAsk`, `matchFold`, `newOptOut`, `heads.error`. It still does **not** reset
  the kind or the options (F§A7) — and must not reset `job` (callers set it right after).
- `go(view)`: unchanged body; add focus to the stage `h1` after render (a `t-ref` + `onPatched`/`requestAnimationFrame`
  guard so it happens only when `state.view` changed).
- **`openJoinerSheet()` shim** (N3): keep the method; it now ensures the schemes are loaded, sets
  `state.joinerSheet.open = true` and, if the view is `start` or `job`, `setJob("new")`. So an old `pb_new_hire`
  patch (`newUpdate("lasting")` then `openJoinerSheet()`, F§E1) still lands on the right job.
- Rail model: getter `rail` → five `{ key, n, group, title, status, state: on|done|auto|todo, can }` following DESIGN
  §4.1–§4.2. `can` for `match`: `!!state.match` (for a Payobook sheet the click calls `changeMatching()`,
  `desk.js:1406`); for `review`: `!!state.rv`; for `apply`: `!!state.rv && canContinue && canApplyRole`.
  `railGo(key)` routes through the existing transitions (`go("job")`, `go("start")`, `go("match")`/`changeMatching()`,
  `go("review")`, `toApply()`), never by setting `state.view` directly — `toApply()` runs the six refreshes (F§I1).
- Progress: `n of 5` = count of `done|auto` steps; bar width = that × 20 %.
- Root markup: keep `div.pbim.pbim-page.pbu-root` > `div.pbu-wrap` for `home` / `ytd`. For the flow views add
  `pbu-root--flow` on the root (removes the root's `22px 24px 40px` padding so the sticky top bar sits flush, F§J3.2)
  and render `pb_updates.Flow` instead of `.pbu-wrap`. Inside the shell, **the rail and the top bar are outside the
  keyed element**; only the stage keeps `t-key="state.view"` (F§A9, risk 4: `UpdReview` takes `rv` once and relies
  on the remount).

### 3.3 Step 2 internals

- **Download:** one handler `downloadForJob()` → job `new` → the existing `downloadJoinerSheet()`; else the existing
  `downloadSheet()`. Show ONE status area fed from `state.download` for every job: make `downloadJoinerSheet` write
  its result into `state.download` as well as `state.joinerSheet` (keep the latter for compatibility). Chip texts
  from DESIGN §6.4 (new short msgids); server refusals (`res.msg`) shown verbatim.
- **Options row:** the same state and handlers as today (`toggleTopic`, `onMonth`, `onCutover`, `toggleLeaveType`,
  `onJoinerScheme`, `setYtdYear`, `onYtdCovers`). For `ytd`, reuse `pb_updates.YtdStart` (ytd.xml:26–50) restyled
  compact, or re-template it inside `FlowSheet` with the same getters — every control it has today stays.
- **Counter / who line:** from `state.heads.total` and `state.heads.people` (§3.4), not `pickedColumns` (an
  over-count, F§C3, F§L).
- **Upload — "read" state (new):** shown when `state.file.name && !state.file.busy && !state.file.error &&
  (state.match || state.rv)`. Columns count = `state.match.columns.length`; rows = `state.match.rows`; own-layout vs
  Payobook sheet = `state.match.fromSheet`. `Replace` = the file input.
- **Split `takeFile`** (`desk.js:960–1016`) into `takeFile(file)` (steps 1–2: guard, read as base64) and
  `_readLoaded()` (steps 3–8, using `state.file.name` / `state.file.b64`). **`rereadFile()`** = set
  `busy/phase/error`, `state.match = null; state.rv = null`, then `_readLoaded()`; called from `onMonth`, `onCutover`,
  `onYtdCovers`, `setYtdYear` **only when a file is held**. It reuses the existing draft (`draftId` stays; the first
  save already carried the file, G51). Note F§C2: a Payobook sheet's own month/date wins over the picked one and sets
  the note line — after a re-read the control shows the sheet's value and the note; that is correct, keep it.
- After a successful read the flow moves on as today (`go("match")`, or `toReview(true)` for a Payobook sheet).
- An invalid date does not block an upload client-side today (F§C2); keep that, the server's sentence lands in the
  drop card's error state.

### 3.4 `sheet_headings` — the one server addition (read-only)

`pb.updates.desk`, new file `models/updates_headings.py`:

```python
@api.model
def sheet_headings(self, job, topic_keys=None, config_id=0, month=None, cutover=None, type_ids=None):
    """The header row the matching download would write, without building the file.
    -> {'ok': True, 'heads': [{'label': str, 'need': bool, 'kind': 'identity'|'field'|'pay'|'check'}],
        'total': int, 'people': int}        # people = rows the download would have (0 for job 'new')
       {'ok': False, 'msg': str}            # same refusal sentence the download would give
    """
```

- `job` ∈ `new | change | oneoff | leave | ytd`. Gate with the desk's own `_gate()` plus whatever each download
  checks before it builds (read each download's first lines and mirror them; do not widen who can see pay-item names).
- **Built by the same code paths as the downloads, not a copy** (F§L, F§D3): refactor each download so its heading
  list comes from a helper that both call — `change`: `_catalogue` + `_sheet_pay_items` (`updates_desk.py:288–368`);
  `new`: `IDENTITY_COLS` + `BLANK_COLUMNS` + scheme items sorted by code + "Pay scheme" + "Mid-month advance" when
  `_company_has_advances()` (`updates_joiners.py:1260–1345`), `need` = Name, Team, Contract start; `oneoff`:
  `_oneoff_ctx`; `leave`: `_leave_cards` / `_part_label`; `ytd`: the figure list + Source. The refactor must leave
  each downloaded file **byte-for-byte the same** (T-01…T-05 prove headings; T-06 proves the files did not change).
- Labels are returned already translated (identity headings are translated in `pb_records`, F§L) — the browser adds
  no heading text of its own.
- Must answer in **under 400 ms** on the largest tenant for every job (T-07). If the lasting pay-item narrowing
  cannot meet that, return the un-narrowed list with `'approx': True`; the screen then shows `about <n> columns`.
- Browser (`refreshHeads()`): key = JSON of `{job, topics, scheme, month, cutover, types, covers}`; debounce 250 ms;
  sequence-guard like `refreshSchemes` (`desk.js:1168–1186`); cache the last 8 answers by key; while busy keep the
  previous headings on screen (no flash); on error or `ok:false` show the muted line `The preview is not available.
  The download still works.` (or the server's refusal) — never block Download or Upload on the preview.
  Called on entering step 2 and whenever an option changes.

### 3.5 The `new` job

- Tile off-reason from `canHire` only (F§D4: the "nobody approves new people" refusal is not in the home payload). On
  entering step 2 for `new`, if `sheet_headings` or the download returns that refusal, it shows in the status area.
- A new-employee sheet is an ordinary lasting file (F§D7): rows that match a person already here are shown under
  "Already here" as changes to that person. Do not hide or block them — the grid already groups them (F§D6).
- Uploading a file of the person's own headings under job `new` works exactly like `change`; the only differences of
  the job are the default sheet (blank), the preview, and §3.6.

### 3.6 Review: shell-owned nav, and the switch that starts on

- `UpdReview`: add `bar: { type: Boolean, optional: true }` to `static props` (a closed list, F§H1); the template's
  bar (desk.xml:1226–1234) renders only when `props.bar !== false`. The shell passes `bar="false"` and draws Back
  (`backFromReview`) and the primary itself: label `continueLabel(reviewCounts(state.rv))` (export the function at
  `review.js:492–499`), enabled by today's `canContinue` rule (`changes > 0 || newPeople > 0 || schemes > 0`), not
  rendered without `canWrite` (today's rule, F§H3) — in that case the nav shows today's no-write line.
- Surround edits per DESIGN §8 are template/SCSS only, plus a little UI state on the component
  (`ui.legend: false`). Filter keys, counts, labels and `setFilter` are untouched.
- **Start on** (A4): extract the block at `desk.js:2599–2616` (in `restoreChoices`) into
  `async switchNewOn(rv)` → returns `{ok, msg}`; `restoreChoices` calls it. In `toReview`, after success and after
  `go("review")`: `if (state.job === "new" && !this._restoring && !state.newOptOut && this.canHire && !rv.addNew &&
  rv.unmatched.some((u) => !u.bound && !u.skipped))` → `await this.switchNewOn(rv)`; on refusal set
  `rv.newNote = res.msg` and render it under the switch row (rose, same place as `ui.newError`). One extra RPC on
  entry (G50: capped at 200 rows server-side; above that the refusal sentence shows).
- `newOptOut`: in the desk's `onChanged` handler for `UpdReview`, when `state.job === "new"` and `rv.addNew` has
  gone from true to false, set `state.newOptOut = true` (so Back → forward does not switch it on again).
- A continued draft keeps what the person left (`_restoring` guard; `draftChoices` already stores `addNew`, F§D5).

### 3.7 Many at once (`pb_new_hire/static/src/js/hiring_patch.js:63–80`)

Replace the body of the patch's branch with:

```js
if (this.canHire) {
    if (this.startJob) { this.startJob("new", { from: "newhire" }); }
    else { this.newUpdate("lasting"); if (!this.state.joinerSheet.open) { await this.openJoinerSheet(); } }
}
```

- Server `many_at_once` and its test (`pb_new_hire/tests/test_hiring.py:296–304`) are unchanged.
- `cameFrom === "newhire"`: the back chip reads `Add employee`, and the chip and Close leave the Updates action and
  return to the studio (use the action service's way back to the previous controller — find how `HubBackChip`
  does it, F§J6 — and verify in the browser that the studio reopens with its draft). If that cannot be made
  reliable, fall back to the Updates home and say so in the report. Close still saves the draft first.
- Reload: if the context does not survive a reload (F§E1, to be verified), the person lands on the Updates home;
  that is acceptable — do not put anything in the URL.
- This is the standalone action only; the hub lens never receives `props.action` (F§A5).
- `pb_new_hire/tests/test_static.py` S1–S5 apply to the changed file.

### 3.8 Two shells (F§E2)

- Standalone action: full width. Hub lens: beside the hub's own 80 px rail, remounted on every lens switch.
- Make `.pbu-root` a size container (`container-type: inline-size`) and write the three layouts as `@container`
  rules: ≥ 920 px rail left (232 px); < 920 px rail on top as a row; < 560 px single column (DESIGN §4, §16).
  No viewport media queries in `updates_flow.scss` except `prefers-reduced-motion`.
- Top bar: `position: sticky; top: 0` inside `.pbu-root--flow` (the scroller). Back chip: shown in the standalone
  action; **not** in the hub lens (the hub draws its own, F§J6) — there the bar starts with the crumb. `Close` in both.
- Nav: `position: sticky; bottom: 0` inside the stage (the studio's own nav is not sticky — F§J3 — this one is, by
  design).
- Sass: never `min()` / `max()` with mixed units (UF6).

### 3.9 Keyboard

- One `useExternalListener(window, "keydown", …, { capture: true })` as the studio does (F§J4): ignore events
  outside the root or while a view is loading; `Enter` + (`ctrlKey` || `metaKey`) → `primary()`.
- It must **not** fire while focus is inside the fix row or the person finder (their own Enter/Esc, F§H4), and the
  name field keeps plain Enter = apply (F§I1).
- `primary()` per view: `job` → `go("start")` if a job is set; `start` → forward if a file is read; `match` →
  `continueMatch()`; `review` → `toApply()` under the same gate as the button; `apply` → `applyNow()` under the
  button's disabled expression (F§I1, verbatim).
- `Esc`: closes the legend popover or the switch strip; never leaves the flow.

## 4. Step-by-step build notes

**Step 1 (`FlowJob`)** — `pb_updates.JobTiles` takes `onPick` and `chosen`; used here and on the home (P3).

**Step 2 (`FlowSheet`)** — options card → preview card → download + upload. The old texts listed in DESIGN §12 are
removed from the templates, not hidden. Keep the sentence `Setting them needs the HR officer role` in
`updates_desk.xml` (it is the tooltip of the leave tile's `Check only` chip; put `JobTiles` usage or that tooltip
string where the test finds it — `test_updates_p4b.py:182–196` reads `updates_desk.xml` — or move the assertion in
the same commit and say so in the report).

**Step 3 (`FlowMatch`)** — getters: `matchNeeds` = columns where `how === "guess"`, or duplicate, or no
target/`ignore` **and** `how !== "memory"` and the person has not set it (`how !== "you"`), or named by the current
`matchRefusal`; `matchDone` = the rest. A column the person changes gets `how = "you"` (today) and is listed in the
top group for the rest of the visit (keep a `Set` of touched `idx`). `MatchRow` is the same template for both groups.
`confirmGuess` should also `queueDraft()` (today it does not, F§F1 — small fix, note it in the report).

**Step 4** — §3.6 and DESIGN §8.

**Step 5 (`FlowApply`)** — every row of "What will happen" is fed by an existing getter (F§I1 table); `WillRow`
takes `{icon, label, line, chip: {tone, text, busy}, fix}`. The lane cards, joiner card, scheme card, month card,
leave card and `YtdApply` become rows; `pb_updates.YtdApply` (ytd.xml:53–72) may be re-templated as a row using the
getters patched in `ytd.js` (`ytdApply`, `ytdCardTitle`, `ytdOutIcon`, `state.ytdOutlook`). The primary button's
disabled expression and `applyLabel` are used **verbatim**. `applyNow` is untouched.

**Done (`FlowDone`)** — same getters, same order (F§I4); `state.rv` must stay alive (risk 10). The rail shows five
ticks, disabled.

**Home (P3)** — DESIGN §13: swap the tiles block (desk.xml:43–81) for `JobTiles` (`onPick = (job) =>
this.startJob(job)`), hero body one line. `draftKind(d)` (`desk.js:531–541`) shows the job's short name when the
draft's choices carry one — `list_drafts` rows do not include choices (F§F2), so keep today's kind label there
unless you add nothing server-side (do not add it; N1).

**Drafts** — `draftChoices()` adds `job: state.job` (opaque JSON, merged key by key, no server change — F§F2).
`continueDraft`: after `setKind(res.kind)`, `state.job = (res.choices && res.choices.job) || jobOfKind(res.kind)`;
for `new` also load the schemes. The draft notice heading is shortened (DESIGN §10).

## 5. Phases — commit and test at the end of each

| Phase | Commit(s) | Gate before moving on |
|---|---|---|
| P1 | `UPDFLOW P1: shell, What to update, Your sheet, sheet headings` (+ `pb_new_hire` landing in the same commit) | T-01…T-12, T-21, T-22; W1–W6, W13 |
| P2 | `UPDFLOW P2: match problems-first, lighter review` | T-13…T-16; W7–W9 |
| P3 | `UPDFLOW P3: apply list, done, home tiles, draft job` | T-17…T-20; W10–W12 |
| P4 | `UPDFLOW P4: translations, walks` then the release | T-23, T-24; W14–W18; §9 |

Every phase: full suites of `pb_updates`, `pb_records`, `pb_new_hire` (baseline failures only), explicit file
staging, push. The screen must be whole at the end of every phase (P1 ships old Match/Review/Apply bodies inside the
new shell, with the shell's rail and top bar, their own old bars still in place).

## 6. Words, translations, lessons

- Every new or changed sentence: English in the template / `_t()`, plus `vi_VN.po` and `id_ID.po` entries with the
  three markers, appended as text (F§M; never `polib.save()`). `id_ID.po` is thin today (67 msgids): add Indonesian
  for **every string of the new flow**, old untranslated strings are not this build's job.
- One whole sentence per string; `_t` with a literal first argument; no `_t` inside a template-literal placeholder
  (G6). Counts use the existing `plural()` helper.
- Parse both `.po` files with the repo's gate (the `PoFileReader` parse, F§M) before release.
- Lessons (R8, F§O): no lesson, practice screen or anchor describes the Updates desk today, so nothing breaks. Check
  `pb_learn/static/src/anchors.json:2202–2207` (`nh-sources`): its sentence "Many at once (the new-employee sheet in
  Updates)" stays true — leave it. Put "Updates has no lesson yet" in the report's open questions.

## 7. Test cases (`pb_updates/tests/test_updflow.py`; tag `pb_updates`, `pb_updflow`; `TransactionCase`)

Fixtures: reuse the common set-up of `test_updates_p3b.py` (hire rights, a scheme with pay items, teams) and of
`test_updates_p2d.py` / `p4` / `p5` for the other kinds.

**Server — headings**

- T-01 `change`: `sheet_headings('change', topic_keys=K)` labels == the header row of `download_sheet(topic_keys=K)`
  for K = each single topic, all topics, all without bank.
- T-02 `new`: equal to the header row of `download_joiner_sheet(config_id)` for no scheme and for a scheme; `need`
  true exactly for Name, Team, Contract start; "Mid-month advance" present only when the company has advances.
- T-03 `oneoff`: equal to `download_oneoff_sheet(month)` for the current month.
- T-04 `leave`: equal to `download_leave_sheet(cutover, type_ids)` incl. an absence-policy type (three columns).
- T-05 `ytd`: equal to `download_ytd_sheet(covers_to)`, incl. Source.
- T-06 The refactor changed no file: for each of the five downloads, decoded workbook cell values, comments and
  the hidden meta sheet are identical before and after (compare against a fixture captured at the baseline commit).
- T-07 Each job answers in < 400 ms with 2,000 demo people (skip-marked `slow` if the harness has no such data;
  then measure on a copy and write the numbers in the report).
- T-08 Refusals: a user who may not open Updates gets the gate's refusal; a job the home marks unavailable returns
  `ok: False` with the same sentence the download returns; an unknown job → `ok: False`.
- T-09 `people` = the row count the download reports (`rows`), 0 for `new`; `total` = `len(heads)`.
- T-10 Labels are translated: with `lang=vi_VN` the identity headings equal those in a Vietnamese download.
- T-11 No side effects: no record created or written (count `pb.updates.batch`, mail messages, layouts before/after).
- T-12 `many_at_once` still returns the action xmlid and `pb_nh_joiners_sheet` (existing test stays green).

**Server — unchanged behaviour the new screen relies on**

- T-13 `save_draft(choices={'job': 'new', …})` then `open_draft` returns `choices['job'] == 'new'`; `kind` is
  `lasting`; an unknown step key is still replaced (F§F3).
- T-14 `judge_joiners` on the unmatched rows of an uploaded blank sheet returns `ok` and one judged row per row
  (what "start on" calls); with 201 rows it refuses with the cap sentence.
- T-15 A blank-sheet row whose name matches a person already here comes back from `review` as a matched row, not in
  `unmatched` (F§D7) — pins the "Already here" behaviour the screen explains.
- T-16 `read_columns` answer still carries `from_sheet`, `rows`, `columns[]`, `truncated` (the "read" card reads them).

**Static (read the files — the only automated front-end net there is)**

- T-17 `updates_flow.xml` is well-formed; every `t-call` names an existing template; no template variable is named
  `lt`, `gt`, `lte`, `gte`, `and`, `or`, `not` (G60); no `t-esc`/`t-out`/`t-att-*` expression calls a JS global
  (`String(`, `Number(`, `JSON.`, `Math.`, `Object.`, `parseInt(`) (G47).
- T-18 Every icon name used in `updates_flow.xml` / `updates_flow.js` (`icon('…'`) exists in the kit registry or in
  `LOCAL_GLYPHS` (F§K: a wrong name silently renders a tick).
- T-19 Every class in `updates_flow.scss` starts `pbu-fl-` or `is-`; the file contains no Sass `min(`/`max(` and no
  `@media` except `prefers-reduced-motion`.
- T-20 The manifest bundle lists the three new assets, with `updates_flow.js` after `updates_desk.js` and before
  `updates_ytd.js`.
- T-21 White-label: no `odoo` (case-insensitive) on any line of `updates_flow.xml`, nowhere in `updates_flow.js`,
  in no new msgid/msgstr; the existing F§N3 tests stay green.
- T-22 `updates_desk.xml` no longer contains the removed sentences (pick five from DESIGN §12, e.g. "They stay
  until changed again", "Blank sheet for new employees", "What happens to each part") and still contains
  `Setting them needs the HR officer role`.
- T-23 Every English string in `updates_flow.xml` and every `_t("…")` literal in `updates_flow.js` has a non-empty
  `msgstr` in `vi_VN.po` and `id_ID.po`, each entry with the three markers.
- T-24 Word budgets (R2): no text node in `pb_updates.FlowJob`, `FlowSheet`, `FlowMatch`, `FlowApply` longer than
  16 words, except those carrying `data-long="1"` (tooltips and popover lines are attributes / inside the popover
  template and are exempt). List any exemption in the report.

## 8. Browser walks (mandatory; console open; screenshots to `docs/handovers/updatesflow/shots/`)

Local database with DEMO people, a scheme with pay items, a one-off item, a leave type with a balance. Each walk at
1440 standalone unless stated; zero console errors or warnings from our code.

- W1 Home → New update → step 1: all tiles, hover, keyboard arrows; each unavailable reason (use a user without
  hire rights; a company without one-off items).
- W2 Job `change`: toggle each topic; the preview headings and the counter follow; no topic → "Pick at least one."
- W3 Job `new`: change the pay scheme; preview shows that scheme's items; three starred headings; download the blank
  sheet; the file's header row equals the preview (open it).
- W4 `oneoff`, `leave`, `ytd`: options, preview, download; a bad leave date shows its error line.
- W5 Upload a Payobook sheet: reading state → straight to step 4; rail step 3 shows "Done for you"; click step 2:
  the "read" card with the green chip; Replace works.
- W6 Upload a file with own headings: step 3; back to step 2: blue chip; change the pay month with a one-off file
  held → the file is read again by itself.
- W7 Step 3: problems on top; Looks right; change a matched column (it moves up, "Chosen by you"); duplicate target;
  refusal with no person column.
- W8 Step 4, job `change`: pills filter the grid; popover opens/closes (click, Esc); fix a red cell from the
  keyboard (focus returns to the cell); person finder; continue without the ones that need attention.
- W9 Step 4, job `new`: the switch is already on and the rows are under "New employees"; switch it off, go Back and
  forward: it stays off; a file with a look-alike name shows the row's reason; a user without hire rights sees the
  refusal.
- W10 Step 5 for each job: rows of "What will happen", chips resolve from "Checking…"; pick a future date → the
  two "what waits" rows appear; apply; Done; Undo where offered.
- W11 Draft: leave at step 4 (Close → toast), Continue from the home → same job, same step, notice heading short.
- W12 Home tiles open step 2 with the job chosen; step 1 shows a tick and can be changed; switching job with a file
  read shows the strip (Switch / Keep).
- W13 Add employee → Many at once → lands on step 2, job `new`, chip "Add employee"; chip and Close return to the
  studio; reload behaviour as found in §0.5.
- W14 Inside the People hub (lens): 1440, 1280, 1024 — rail left then on top; no horizontal page scroll; sticky
  bar and nav behave inside the lens; switch lens and back: flow gone, draft on the home.
- W15 Standalone at 820 and 390 wide.
- W16 Vietnamese and Indonesian: every step (set `translate="no"`, G92; clear cached translations, NH62).
- W17 Keyboard only, start to Done, for job `new`; `Ctrl`+`Enter` on every step; it does not fire from the fix row.
- W18 Reduced motion on: nothing animates. Read-only user: can walk to step 5 and sees the may-not-apply line.

Score the result against the owner's bar (ledger R4) and the word rule (R2), honestly, in the report; put a
side-by-side of each step against the prototype in `shots/`.

## 9. Release (the owner's standing rule: one script)

Databases: **payobook, payobook_template, p0clone, rize, sudima** — never `abm`. One addons directory (`CLAUDE.md`).

1. Merge `updflow` into `19.1` (no rewrite), push.
2. `ssh Payobook19v2 'tail -40 /opt/deploy-notes.md'` — a `HOLD`, or a `START` without `DONE`, means stop and tell
   the owner.
3. Tier **normal** (screen change + one read-only method; no data change): read the usage header of
   `tools/release.sh`, then release `pb_updates` and `pb_new_hire` with upgrade on all five databases
   (`WHO="Codex UPDFLOW" tools/release.sh normal pb_updates,pb_new_hire` — the upgrade list defaults to the same
   two modules; run it from a checkout whose HEAD is the merged commit). Not `OK` → stop and report the log.
4. Only when nobody has been active on rize, payobook or sudima for 15 minutes.
5. Verify + NOTE line: trees identical to the commit; manifest = installed version ×5 for both modules; asset
   attachments rebuilt; zero ERROR/Traceback since start; five sites answer 200.
6. Live proof on **payobook only**, signed in by the owner or the QA login the owner provides: W3, W5 and W13 with a
   `DEMO`-prefixed person, stopping before Apply (or applying a one-person DEMO change and undoing it). On rize and
   sudima: open step 1 and step 2 for job `change`, look, leave. Create nothing on rize or sudima.
7. Never store a password; ask the owner to sign in.

## 10. Report back — `docs/handovers/updatesflow/UPDFLOW_REPORT.md`

1. What was built per phase, commit hashes, module versions before/after.
2. Test counts per module before/after, named baseline failures, the command line used, T-07 timings.
3. Every deviation from DESIGN or this handover, and why (including any sentence kept longer than its budget).
4. Each NOT VERIFIED in the facts that you resolved, with the answer (font, back chip in the lens, reload).
5. Walk results W1–W18 with screenshot paths; the self-score against R2 and R4.
6. Rules removed from `updates_desk.scss` and the grep that proved each unused.
7. Release result (log tail, NOTE line).
8. New ledger entries.
9. Open questions for the owner **in plain non-technical English** — at least: is it right that choosing "Add new
   employees" switches on adding unmatched rows as new people (A4); should Updates get a lesson; anything in the
   prototype you could not match.
