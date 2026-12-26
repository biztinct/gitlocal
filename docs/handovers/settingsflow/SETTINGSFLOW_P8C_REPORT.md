# SETTINGSFLOW P8c — report ("everything in place", part 3c: Workflow Studio, Set up Workforce, Attendance connectors)

Built from `SETTINGSFLOW_P8C_DESIGN.md` (binding, judge panel option C) and `SETTINGSFLOW_P8_HANDOVER.md` §0, §1, §3–§6,
in worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`). A first builder was paused mid-build; its
uncommitted work was kept (it matched the design), rebased onto `origin/19.1` (which by then also carried the review
fixes `6c3c6187f`, kept alongside), finished, tested and reviewed here. Ledger: SF87–SF89 (SF80–SF86 were taken by the
review fixes; the design's "SF80–SF82" are these three).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `530866c63` | deployment log: P8c in preparation (earlier session) |
| `46eb9a9c6` | SETTINGSFLOW P8c: the three builders inside Settings (+ ledger SF87–SF89) |
| `56172f437` | the Workforce studio's narrow-centre rows inside Settings (deviation 6) |
| this commit | this report; deployment log: ready, waiting for release hours |

## 2. Tests (local, `~/odoo19`)

Same command both sides: `-u pb_settings,pb_workforce_setup,pb_lifecycle --test-enable --test-tags
/pb_settings,/pb_workforce_setup,/pb_lifecycle` on copies of `sf_p8c_base` (= `sf_p8b_base` brought up to the rebased
`19.1`: pb_guided_studio, pb_clock, pb_contracts, pb_form_studio_contracts, pb_learn, pb_leave_setup, pb_org_structure,
pb_pay, pb_people upgraded). Before = `origin/19.1`'s three modules (`git archive`) in a folder ahead of the worktree
(`sf_p8c_tb`); after = this branch in the real layout (`sf_p8c_tr`).

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 296 | **307** (`test_settings_p8c`, 11 tests) |
| pb_workforce_setup | 122 | 122 |
| pb_lifecycle | 175 | 175 |
| **result line** | 463 run — 3 failed, 3 errors | 472 run — 1 failed, 1 error (first run) |
| pb_settings alone on the final code (`sf_p8c_tr2`) | — | **307 — 0 failed, 0 errors** |

**Failing-name diff.** Only after, first run: `TestP8cStatic.test_t3_slim_list…` — this phase's own test (its media-block
finder did not allow the blank lines left after comments are stripped); corrected, green on the rerun. Both sides:
`pb_lifecycle TestWorkflowStudio.test_wf2p5b_p1_english_is_byte_identical` (a model's `_workflow_effects` on the local
data, untouched here). Only before (5 names): the usual frozen-folder artefacts (`TestSettingsHomes.test_t1`,
`TestStepWords.test_t4`, `TestP5aStatic.test_02_trimmed_menu`, `TestSetupStatic.test_s2_every_icon_exists`,
`TestWorkflowStudio.test_wf2p5c_t8…` — they walk sibling folders or the icon registry from the frozen copy). **No new
failing name.** No test pinned `wf2-p6b` or the three versions (SF40); the P8c test's own pin of pb_guided_studio
19.0.1.9.0 was dropped (the review fixes moved the shell to 1.9.1; P8c does not touch it).

Earlier tests amended (listed, not hidden): `TestInPlaceStatic.test_t10` (INPLACE count 59 → 64), `test_settings_p8a`
`_BUILDERS` (+ the five refs) and `_SCREEN_FILES` (+ `pb_lifecycle/static/src/js/workflow_studio.js`).

| # | Test | Where | Result |
|---|---|---|---|
| T1 | static: every P8c addition in setup_studio.js/.xml and workflow_studio.js sits behind `props.inSettings` (or `!this.props.action` in the door); `initialStep`'s old body byte-identical after the new branch. **Run time, before (8070) vs after (8069), same database**: SetupStudio from its action, from the old tag `pb_workforce_setup`, with `pb_wfs_step: "clocks"`, and reloaded on `?step=weeks` — top bar hash `9dcbafc5:884` on all, same step, same page names and addresses, `?step=weeks` survives; Workflow Studio as a client action — iframe `src` identical (no `settings`, `v=wf2-p6e`), home page header hash `e9c6499:470` identical; a client door from it still says "Back to Workflow Studio" and returns to the same workflow on its own screen | test + walk | pass |
| T2 | spy on `history.pushState/replaceState` and the page title: opening the three steps, all seven Workforce steps clicked, Next, a shift saved and one removed, creating a workflow in the iframe → **0 calls**, address unchanged (the only calls are the deliberate door / Back navigations of T5) | walk | pass |
| T3 | (a) static: the five INPLACE lines exact; finders name `pb_workforce_setup_studio` / `pb_workflow_studio`, never the old tag; no imports; every slim-list selector naming `.pbgs-work/-steps/-side` is a `>` chain; the give-back block and its 760 px query. (b) builder class on, pin persists ("1"/"0"), side hidden. (c) **computed styles**, inner studio in Workforce › Settings at 1440 (slim) vs the studio on its own at 1100: columns `210px …`, rail sticky / top 72px / max-height none / overflow visible / 210 px, step padding `9px 10px` / flex-start, status line `white-space: normal`, title `flex: 0 1 auto`, side static / column 2 / one column / visible — **all equal**; the inner rail stays 210 px under the mouse (the outer one opens to 260). (d) **refactor proof**, before vs after at 1280 / 1039 / 700: Formula Engine, Integrations, Insurance & Tax — columns, list width, side display, rail position, focus width 260, pin width 246 **identical** | test + walk | pass |
| T4 | gates unchanged (no gate code touched: Workforce steps behind `hr_attendance.group_hr_attendance_officer`, Workflow Studio behind designer / system). Forced broken screen for `workforce_setup` and `workflow_studio`: "This screen could not be shown inside Settings." + "Open it full screen", page keeps working, and Alt+↓ moved the **Settings** step again (keys back with the page). Client actions removed before opening: facts + "Open Workflow Studio" / "Open Attendance connectors"; the latter opens the `pb.clock.connector` list | walk | pass |
| T5 | (a) mounted inside Settings with no action: no error. (b) a client door from the frame (`pb_approval_matrix` with an origin): no TypeError; the target's chip says "Back to Settings"; Back → Settings › Workflow Studio, iframe on workflow 253, People view, Build tab (`origin=` in `src`), `pbsf.wfs.origin` gone. (c) an origin 11 minutes old: ignored and removed, home page. (d) a record list (act_window) door: opens on top, "Back to Settings" → the step, iframe on its list. (e) static: the only `props.action.context =` write is after the inside-Settings branch that returns | test + walk | pass |
| T6 | pb_guided_studio untouched by P8c (static: no `pbsf`, `inSettings`, `ownKeys`, `pbSettingsGuard`). Run time before vs after: Add employee root 9,721 chars, Leave policies 18,302, Workforce setup (own screen, Shifts) 20,019 — top-bar hashes identical. **T6b** tripwire: the shell's modifier rules target exactly {steps, rail-top, step, step small, step-t, side, work} | test + walk | pass |
| T7 | no new `_t(` or template text in the three modules (the diff only REMOVES words inside Settings: the bold crumb and the iframe hero). `.pot` / `vi_VN.po` unchanged; `PoFileReader` parse clean (pb_settings 1,050 / 1,050, pb_workforce_setup 827 / 827, pb_lifecycle vi 2,122); no "Odoo" | test + parse | pass |
| T8 | focus inside the frame, and nothing focused: Alt+↓ moves the INNER step (Holidays → Time clocks → Check and go live), Settings step and address unchanged. Focus on the Settings list: Alt+↓ moves the Settings step (the inner guards ran). Page reopened straight onto the step (inner shell mounted first): Alt+↑ moved the inner step only. First time, step 4: Ctrl+Enter pressed the studio's "These rules are right. Confirm" once (its own check answered "These rules cannot be confirmed yet…" on this data), Settings' Next not pressed | walk | pass |
| T9 | a refusing step guard: a Settings icon click, the First time → Later on switch, the shell's `go` (what Learn's switch calls) and the Settings footer Next **all stayed** (guard asked 4×; mode stayed First time). A real edit (Overtime rate 150 → 160, not yet saved) then a Settings icon click: saved by the step's own guard, moved; back → 160; put back to 150 the same way. Workforce menu: `env.pbWorkforce` **exists** in the Settings lens; with the grouped menu on (simulated) switching lens ran the guard and stayed | walk | pass |
| T10 | Attendance connectors opens on "Time clocks" every time (7 steps on its rail), including straight after Set up Workforce; moving inside it does not touch the remembered step. Set up Workforce: Holidays → leave → back → Holidays; the advanced-rules door from step 4 → "Back to Workforce settings" → the step, studio on step 4 | walk | pass |
| T11 | static: the rail-scroll effect reads `:scope > .pbgs-work > .pbgs-steps …` only | test | pass |
| T12 | Full screen: Set up Workforce → the studio on its own (landing step) with "Back to Workforce settings" → back on the step; Attendance connectors → the studio on "Time clocks" → back; Workflow Studio → its list (the iframe screen has no back chip, as with the old Open; the browser's Back returns to the step) | walk | pass |
| T13 | inside Settings the home page has no eyebrow / title / line; "Create workflow" right-aligned (0 px from the edge); on its own screen the home page header is byte-identical (hash before = after) | walk | pass |

## 3. What each builder shows inside Settings

| Step (page) | The screen | Hidden inside Settings | Still shows | Behind Full screen |
|---|---|---|---|---|
| Set up Workforce (Workforce) | `pb_workforce_setup_studio` in a window-high frame | its back chip (empty trail); the bold "Workforce setup" in its crumb | company name, "N of 7 steps done", the "…" Workforce-menu switch (sticky at the top of the frame); its own 7-step rail with ticks and warnings; every step with its footer, Confirm and Ctrl Enter hint; the "See it on a real person" card under the step; toasts, dialogs, drawers | nothing |
| Attendance connectors (Workforce) | the same studio, opened on "Time clocks" | same | same; any of the seven steps can still be chosen | nothing |
| Workflow Studio (main) | the iframe app in a window-high frame (≥ 600 px) | the home page's eyebrow, title and line | everything else: search, cards, Create workflow, the editor with Build / Try it out / Review / Activity, sheets, toasts | nothing |

Full screen opens the card as the old Open did; the inner step / open workflow is not carried into it (out of scope).

## 4. Walks

Local `sf_p8c_ui` (= `sf_p8b_ui` + this branch + the rebased 19.1 modules), the walk user (`platform.recovery`, SF26)
with a run-time password (scratch file, deleted), headless shell over CDP with a small HTTP driver (SF28/SF78).

| # | Local | Server copy |
|---|---|---|
| W1 | Set up Workforce: "Walk shift P8c" and "Walk shift P8c B" added with "Start from blank" → Save; a leftover "Walk shift P8c W4" removed ("“Walk shift P8c W4” is removed." toast, bottom-centre of the window); leaving the step: **"Shifts: 8" → 9**. Rules: Overtime rate 150 → 160 → 150 (saved by the guard on leaving). Workflow Studio: "Walk workflow P8c" created inside the iframe ("Saved"); a door to the Approval Matrix and Back → the same workflow, view and tab. "Live workflows: 0" is read again on leaving (a draft is not live, so the number stays). Attendance connectors: lands on "Time clocks" (no connector paired locally; drawn only) | "Walk shift P8c clone" added: **"Shifts: 5" → 6** on leaving; Attendance connectors on "Time clocks"; Set up Workforce back on the step left. Workflow Studio: "Walk workflow P8c clone" created ("Saved"), a client door and "Back to Settings" → the same workflow (2212). 0 address / title writes while moving through all seven steps |
| W2 | Inner middle (dock open, list slim): **1440 → 614 px** (floor 440 met), 1280 → 454, 1180 → 354, 1179 → 353, 1040 → 250, 1039 (one column) → 325, 760 → 358; ≤ 759 the studio's own phone strip (619 / 560 / 250 px at 759 / 700 / 390). Dock collapsed 1440 → 838; pinned list at 1280 with the dock collapsed → 494. **No sideways scroll** of the page, action area, frame or Settings work at any width; inside the studio, step 1 scrolled 50 px at 1280 and step 7 40 px at 1040 before the fix of deviation 6, **0 px on all seven steps after** (1440 / 1280 / 1180 / 1040 / 760). Hover / focus open the Settings list at 260, pin 240 (+ stored "1"/"0"); the inner rail never widens. Frame 750 px high at 900; inner root scrolls (3,107 / 748 px), top bar sticky, footer reachable. Workflow frame 750 px at 1440×900, never below 600 | 1440 → 614 px middle, 1280 → 454, 1039 → 325, 700 → phone strip; first copy: the shift list scrolled **50 px sideways at 1280** (deviation 6, fixed in `56172f437`); second copy: **0 px on all seven steps** at 1440 / 1280 / 1180 / 1040 / 760 / 700 |
| W3 | Workforce mission: its rail (Today → Settings) leaves and returns to the step with the studio on the step left; ⌘K opens the mission palette with the studio open, Esc closes it; the studio's advanced-rules door leaves and "Back to Workforce settings" returns to the step on step 4; `env.pbWorkforce` exists in the Settings lens | the mission rail (Today → Settings) returns to the step with the studio on the step left |
| W4 | First time on Workforce (local copy not live): Set up Workforce draws in the frame, the Settings footer "Next: Kinds of leave" sits under the frame; Settings Next ran the studio's guard and moved; Set up Workforce marked done (shifts exist) | — |
| W5 | Full screen 7.02:1, focus ring 2 px; Settings rail as in P8b. Inner rail inside Settings = its own screen: titles 15.98–17.26:1, status lines done 4.67, warn 4.65, current 4.76, **todo 4.41** (the same 4.41 on the studio's own screen: pre-existing, the shell's grey, not touched); crumb company 4.76; step focus ring 2 px. Buttons and inputs inside the frame compared with the own screen (P8b's `__diff2` method): Shifts 7 of 7 and Rules 27 of 27 identical (font, weight, colour, background) | inner rail and Full screen contrast the same as locally (todo line 4.41 = the own screen) |
| W6 | Vietnamese: "Lần đầu / Về sau", "Thiết lập lực lượng lao động", "Ca và tuần làm việc vận hành thế nào?", "Toàn màn hình", the seven inner steps ("Ca làm việc" … "Kiểm tra và bắt đầu áp dụng"), "Các quy tắc này đã đúng. Xác nhận"; Workflow Studio inside Settings: "Quy trình riêng nào của bạn chạy ở đây?", "Tạo quy trình", "Tìm quy trình…", "2 quy trình". Pre-existing English seen: the step title "Attendance connectors" (pb_clock's card label) and the product name "Workflow Studio" | — |
| W7 | console: 0 errors from the page; only the four deliberate warnings of the T4 broken-screen test and the local copy's website-logo 500 (SF6) | 0 errors / warnings from the page |

Screenshots: none were taken in this phase (measurements only).

## 5. Server test copy

`ops/claude_clone.sh up pb_settings,pb_workforce_setup,pb_lifecycle,pb_guided_studio,pb_leave_setup,pb_org_structure,pb_pay`
(WHO "Opus SETTINGSFLOW P8c clone"; the four review-fix modules were upgraded too because this commit carries them): first
on `a94d68475` (now `46eb9a9c6`; 03:02–03:06 UTC), again on `63be01097` (now `56172f437` after the rebase) after the narrow-middle fix (03:36–03:40 UTC); p0clone →
`claude_clone`, upgrade **0 ERROR / CRITICAL**, versions pb_settings 19.0.1.20.0, pb_workforce_setup 19.0.1.9.1,
pb_lifecycle 19.0.1.22.2, pb_guided_studio 19.0.1.9.1; `127.0.0.1:8099` answered 200. The walk user's password and the
designer and attendance-manager roles were set on the copy only (odoo shell, password through stdin, never on the
server's disk). W1–W3, W5, W7, the T2 spy and a T8 key check (Alt+↓ inside the frame moved the inner step only) walked
through an ssh tunnel. `drop` 03:45–03:46 UTC: service inactive, database gone, `/tmp/claude-clone` gone. Every START
has its DONE (SF52). `odoo-server`, nginx and PostgreSQL were not touched.

## 6. Release

**Not released: outside the Sydney release window** (finished Tuesday 8 December 2026, about 2:50 pm Sydney; the window
is Mon–Fri 1:00 am–12:59 pm and all weekend). Deployment log row "Settings in place, part 3c" set to **Ready — waiting
for release hours**; commits pushed to `19.1`.

To release (normal tier, in the window, after reading `/opt/deploy-notes.md` and waiting for any open START):
`WHO="Opus SETTINGSFLOW P8c" tools/release.sh normal "pb_settings,pb_workforce_setup,pb_lifecycle" "pb_settings,pb_workforce_setup,pb_lifecycle"`
— **together with or after** the review-fix row (pb_settings 19.0.1.20.0 contains those fixes; pb_guided_studio
19.0.1.9.1, pb_org_structure, pb_leave_setup and pb_pay belong to that row). Then verify all five databases (versions,
byte-identical trees, clean log) and look at Workforce › Settings (both steps) and main › Workflow Studio on
payobook.com as the QA user (main › Workflow Studio is drawn only if that login has the designer role).

## 7. Deviations

1. **Key ownership also follows the focus (SF88).** The design made the Settings page give up Alt+↑/↓ and Ctrl+Enter
   whenever the Workforce studio is drawn. With the focus on the Settings page's own controls (its list, Full screen)
   nobody would then answer the keys (the inner studio ignores keys typed outside it). Now the studio owns them while
   the focus is inside its frame or nowhere (body), and the Settings page keeps them otherwise. Still deterministic
   (exactly one listener is active), tested in both mount orders.
2. **Workflow frame `min-height: 602px`** (600 + its two border pixels), so the iframe's own 600 px is never cut.
3. **The crumb's "·" separator** before the company name is left out inside Settings (the bold title before it is gone).
4. **Ledger numbers**: SF87–SF89, not SF80–SF82 (taken by the review fixes).
5. **pb_settings carries the review fixes.** This branch was rebased on `19.1`, which holds the review fixes
   (`6c3c6187f`, pb_settings 19.0.1.19.1, pb_guided_studio 19.0.1.9.1, pb_org_structure, pb_leave_setup, pb_pay), not yet
   released. pb_settings 19.0.1.20.0 contains them, so P8c must be released **together with or after** the review-fix
   row of the deployment log (both are ready and waiting for the Sydney window).
6. **Narrow middles inside the Workforce menu (found on the server copy, fixed in pb_settings only).** With the
   Workforce dock open the studio's middle is 454 px at 1280, 354 at 1180 and 250 at 1040 — narrower than the studio
   ever is on its own screen, whose narrow-centre rules are keyed on the WINDOW (≤ 1040 / ≤ 600 px). Step 1's shift
   list scrolled 50 px sideways at 1280 and "Check and go live"'s publish card 40 px at 1040. Answer, scoped to
   `.pbsf-embed--studio` inside the 760 px query (pb_workforce_setup unchanged): the shift rows always use the studio's
   own ≤ 1040 px arrangement (name and summary on one line, the bar under them; the hidden time axis's 200 px column
   dropped), and its ≤ 600 px phone arrangement when the list itself is ≤ 400 px wide (a container query on the list,
   as the studio's own day cards use; the list holds no fixed layer, so the containment traps nothing); the publish
   card's text keeps its 240 px unless the middle is narrower and its large button may wrap. Afterwards all seven
   steps scroll 0 px sideways at 1440 / 1280 / 1180 / 1040 / 760 (lists that scroll inside their own box — the people
   table, the 12-week plan — are unchanged).
7. Not changed (reported as the design asked): leaving Settings through the classic menu, breadcrumbs or the app
   switcher loses unsaved typing in a Workforce step exactly as on its own screen; Full screen opens the landing step,
   not the inner step the person was on.

## 8. Every Settings step that still has an Open button

Scripted twice. (1) Run time, as the platform user on `sf_p8c_ui`, every Settings page (main + Home, Calendar, Payroll,
People, Hiring, Workforce, Expenses, Insights, Compliance, Talent, Learning), every step in Later on: a step with cards
that is neither in place nor inline, or in place with cards kept as Open → **none on any page** (main 23 steps, Home 3,
Calendar 2, Payroll 2, People 6, Hiring 6, Workforce 5, Expenses 4, Insights 1, Compliance 1, Talent 4, Learning 5).
(2) Static, every step ref in `SETTINGSFLOW_INVENTORY.md` against INPLACE + INLINE:

| Step | Why it keeps links |
|---|---|
| Original application settings (`native_apps`, platform only) | rows that open the native settings menus — by design, not a setting |
| The main page's `hiring` category | drawn only where the Hiring menu is absent — on none of the five sites (P8a deviation 7) |
| Attendance calculation (5 steps, `attendance_calculation/…`) | hidden on every site (pb_workforce_setup is installed everywhere) |

Platform-only links: Companies & Tenants are tabs in place since P8b (no Open). A step whose screen cannot be drawn for
a reader (module absent, screen refused, padlock) still falls back to its facts and an Open button by design (T4).

## 9. Learn lessons whose Show-me pointed at a removed Open button

**None.** `pb_learn` (content `learn_content.json`, the journey library, the helper's screen map) and the authoring
generator (`docs/tutorial_poc/author`) have no anchor on `pb_workforce_setup_studio`, `pb_workforce_setup`,
`pb_workflow_studio`, their xmlids (`action_setup_studio`, `action_pb_workflow_studio`, `action_workspace_setup`), the
cards `workflow_studio` / `setup` / `attendance_connectors`, or a `data-card` on them. The only mention is the Settings
group line "Approvals (the Approval Matrix) and Workflow Studio: who signs off what, in which order." — still true.
For the Learn catch-up: inside Settings the helper sees the Settings page, not "Workforce setup" / "Workflow Studio"
(SF12 grounding on the action tag) — no lesson depends on it today.

## 10. New gotchas (ledger)

SF87 a guided-studio shell inside a Settings step — what leaks, the child-combinator + give-back answer, the T6b
tripwire; SF88 `keys: "own"` and why mount order makes "first listener wins" unreliable; SF89 Workflow Studio's
in-Settings door (no `back`, one-shot origin hand-back) and the Workforce studio's in-Settings step memory.

## 11. For the next part

- P8 is complete: no Settings step opens a screen any more except the native-settings links.
- Local databases kept: `sf_p8c_ui` (walk data: shifts "Walk shift P8c" and "Walk shift P8c B", draft workflow "Walk
  workflow P8c"; the walk user's language is Vietnamese again, as before) and `sf_p8c_base`; the test copies
  `sf_p8c_tb`, `sf_p8c_tr`, `sf_p8c_tr2` can be dropped.
