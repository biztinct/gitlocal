# SHELLMOVE P2 — Add employee's page chrome moves onto the shared shell

Read first, in order: `SHELLMOVE_LEDGER.md`, `SHELLMOVE_P1_REPORT.md` (the shell API as built + "Traps for P2"),
`SHELLMOVE_FACTS.md` sections B, D, E (facts S54–S93, S116–S125; verified at `27099d9e8` — do not re-derive, but
re-check line numbers: `pb_new_hire` is edited by other sessions every day), `docs/design/GUIDED_STUDIO_STANDARD.md`,
`docs/handovers/newhire/NEWHIRE_LEDGER.md` (gotchas NH1–NH34 bind). Work only in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/shellmove`; first `git fetch && git rebase origin/19.1` (or merge)
so you start from today's Add employee. Fetch + rebase before every commit; if a rebase conflicts inside
`new_hire_studio.js/xml`, keep the other session's step/offer logic verbatim and re-apply only the chrome change.

Standing rules: "Odoo" never in a user-visible string; English + vi_VN + id_ID for any new string; Lucide icons, no
emoji; no credentials in the repo; never `abm`; nothing changed by hand on rize or sudima; tests local only.

## 1. Goal and the bar

`pb_new_hire`'s studio stops carrying its own copy of the page chrome (top bar, rail, footer navigation, toast,
dialog, loading/error frames, three-column grid, their SCSS) and renders through `GuidedStudio` /
`useGuidedStudio` from `pb_guided_studio`. **Step content does not move and does not change**: every `Step*`
template and `step_*.js`, `RecordPanel`, the drawer, the pay builder block, all server code.

**The bar: at 1440 px and 1280 px wide, a person cannot tell the difference** — same positions, sizes, colours,
words (English), same behaviour of every button, shortcut, dialog and toast. Prove it by an element-by-element
before/after comparison (section 5). Architect rulings on the only allowed differences (A1–A6):

- A1 Widths below 1180 px follow the standard's breakpoints (1179 / 759) for the chrome; Add employee's own
  step-content rules at 820 / 600 stay.
- A2 The side column takes the shell's height rule (S39: 46 px app-bar allowance + 76 px bottom room) — a fix.
- A3 A step in the warn state shows the standard's triangle icon in its dot instead of the number.
- A4 The step-change rise is the shell's (`pbgs-rise`); remove the animation from `.pbnh-step-in` so the two do not
  nest (P1 trap). Scroll on step change stays smooth (`scroll: "smooth"`).
- A5 Vietnamese / Indonesian wording of "Skip to the end" and "Optional, with defaults" becomes the shell's (S93).
- A6 `Alt+↓/↑` now also work here (harmless).
Anything else that differs is a defect: fix it, or if only a shell change can fix it, add a generic optional
modifier/prop in `pb_guided_studio` (never restyle a `pbgs-` class from Add employee's stylesheet — standard §9),
default = today's Leave policies behaviour, and list it in the report.

## 2. How (binding choices)

1. `pb_new_hire/__manifest__.py`: add `pb_guided_studio` to `depends`; bump the version (minor).
2. Root: `rootClass="'pbnh'"` → `div.pbim.pbgs.pbnh`, so all `--pbnh-*` tokens and the ~600 lines of step CSS keep
   working. Replace `this.root` uses with `studio.rootEl` (S72).
3. `GuidedStudio` props: `header=false` (steps keep their own eyebrow/h1/lead, S55); `showSaved=false` (S65);
   `skip={disabled: !ready, title: skipTitle}` and hidden after a result (S60); `kbdHint=true`; `backTitles=true`;
   steps get `group` (`required` for who/role/pay, `optional` for sched/docs/welcome, `finish` for check), `n`, and
   keep `next` (S54); `crumbs=["People","Employees","Add employee"]` (translated as today); slot `back` =
   `HubBackChip` exactly as today (S29); `asideLabel` "The record so far"; the aside holds the one white card:
   `div.pbnh-card.pbnh-pv` + `RecordPanel` inside the `facts` slot — move the scroll to the shell's aside and fix
   `record_panel.js:24` (`closest(".pbnh-pv")`) accordingly; at ≤1179 the single card must span the full width of
   the side area (shell modifier if needed).
4. Coach anchors (S87, P1 trap): pass `railCoach="'nh-rail'"` and `asideCoach="'nh-record'"`, and extend
   `pb_learn/tests/test_anchor_registry.py` so that `railCoach="'key'"` / `asideCoach="'key'"` in the scanned file
   count as the anchor (smallest possible change to that test; both `test_01` and `test_05` stay green). Confirm in
   the browser that `[data-coach="nh-rail"]` and `[data-coach="nh-record"]` exist in the DOM.
5. Loading, error, no-access, no-team: the detailed skeleton goes in the `skeleton` slot (three children); the three
   cards go in the `state` slot with `state=true`; same markup and words as today (S70).
6. Hook: `steps`, `status: key => this.status(key)` (the host keeps its own `status`, `nh.seen`, `persist` and the
   "seen on arrival" rule — S56, S57; do not use the shell's `seen`), `initialStep: () => this.initialStep()` (S67),
   `scroll: "smooth"`, `primary: () => this.primary()`, `beforeLeave: opts => this.beforeLeave(opts)` (S63,
   `{forceLeave}` must arrive), `dirty: () => false` (no browser unload prompt, S63), `inactive` = dialog open /
   loading / no data / after result as today (S62). No step is ever locked (S60).
7. **Methods that must stay on `NewHireStudio.prototype` with today's signatures, because `pb_joining` patches or
   calls them (S79, S80, S117):** `go(key, field)`, `status(key)`, `ask(key, methodName, args, apply)`,
   `later(key, ms, fn)`, `ask_({title, body, ok, cancel})`, `toast(msg, {kind, action, ms})`, `persist()`,
   `nh.seen`, `nh.step` (keep it in step with the shell's current step — one source of truth, the other mirrored),
   `again()`, `patch`, `pickTeam`, `openOfferDoor`, `sendDraft`, `refreshDocs`. `go` does the host bookkeeping
   (seen, persist, URL state as today) and delegates the move to the shell with `{focus: "pbnh-f-" + field}`; a
   jump to a field on the CURRENT step must still focus it (the shell's `go` returns early — P1 trap; S84: the pay
   builder's `#pbnh-f-wage`). `ask`/`later` stay Add employee's own (model-method-name form, never throws).
   `toast` delegates to `studio.toast(msg, {kind: kind || "ok", action, ms})` (icons must not disappear). `ask_`
   delegates to `studio.confirm({title, line: body, ok, cancel, safe: "cancel", scrimCancels: true})`; the words
   "Leave" / "Stay here" stay in Add employee's catalogue (shell test_23).
8. Keyboard: the shell owns Ctrl/⌘+Enter, Alt+arrows, dialog Esc/Tab. Add employee keeps ONLY its
   Enter-moves-to-next-field handler (S62), with the same exclusions. First mount still focuses the first empty
   field (S61).
9. Delete from `new_hire_studio.xml` the chrome template parts now drawn by the shell, and from
   `new_hire_studio.scss` every shell-level rule (S74) **that no remaining template in `pb_new_hire`, `pb_joining`,
   `pb_pay_builder` or `pb_pay_package` still uses** — grep each class before deleting; classes used inside step
   content (`pbnh-btn*`, `pbnh-card`, `pbnh-chip*`, `pbnh-hint*`, `pbnh-pad`, `pbnh-col`, `pbnh-lab`, `pbnh-link`,
   `pbnh-spin`, `pbnh-facts`, `pbnh-ready`, `pbnh-ring`, `pbnh-pv-*`, `pbnh-scrim--side`, `pbnh-skel*`, `pbnh-fail*`
   …) stay. Keep all keyframes still referenced. No class aliases.
10. `test_static.py` S5/S6 (S91) and `pb_new_hire.pot`: remove msgids that no longer exist, keep ≥ 300 `_t` calls.

## 3. Non-goals

No change to any step, to the record panel's content, the payslip example, the joining patches' behaviour, the pay
builder, server code, access, or `pb_workforce_setup` / `pb_updates`. No restyle. No new feature.

## 4. Tests (local only)

Baseline first, then after: full suites of `pb_new_hire` (182+), `pb_joining` (84), `pb_pay_builder` (48),
`pb_pay_package` (24), `pb_guided_studio`, `pb_leave_setup`, and `pb_learn`'s `test_anchor_registry`. Only failures
present in the baseline may remain; name them. Commands/baselines: `NEWHIRE_P8_REPORT.md`, `JOINING_REPORT.md`,
`LEAVEPOLICY_REPORT.md`, ledger SM1–SM3.

## 5. Browser proof (local copy, console open; this is the acceptance test)

a. **Before/after comparison**, old code vs new code on the same database copy, at 1440 and 1280 wide, for each of
   the 7 steps plus: loading skeleton, no-access card, load-error card, add-a-team card, toast (ok / error / with
   action), leave dialog, done card after Send. Compare position, size, colour, font and text of every chrome
   element and of the first/last element of each step body. Zero differences outside A1–A6.
b. Full walk: a complete DEMO hire from step 1 to Send; resume after reload ("Your unsent hire was kept" toast with
   "Start again"); Skip to the end disabled then enabled; Ctrl+Enter; Enter moves field to field; rail "Suggested.
   Check it" turns green on arrival; leave dialog (Leave / Stay here, Esc, click outside); `?step=pay` deep link.
c. `pb_joining`: bring a joining across into the studio (rail lines rewritten, six steps seen, toast on error),
   the offer door (`openOfferDoor` → docs step), "Keep your unsent hire?" dialog. Pay builder inside step 3: the
   jump that focuses `#pbnh-f-wage`.
d. Widths 1180, 1024, 820, 390: usable, nothing clipped, side card present; vi_VN and id_ID once each.
e. Leave policies still identical (quick walk) if you touched the shell.

## 6. Commit, release

Commits (explicit staging): "SHELLMOVE P2: Add employee renders through the shared shell" (+ a separate shell
commit first if you added a modifier). Append rulings A1–A6 and new gotchas to `SHELLMOVE_LEDGER.md`. Rebase,
rerun the suites, merge into `19.1` without rewriting history, push. Check `/opt/deploy-notes.md` (ssh
`Payobook19v2`); a START without DONE → wait up to 20 minutes, then stop and report. From a checkout whose HEAD is
the merged commit, tier **risky** (Add employee is the product's busiest set-up screen):

    WHO="Opus SHELLMOVE P2" tools/release.sh risky <modules>

where `<modules>` = `pb_new_hire` plus `pb_guided_studio` and/or `pb_learn` only if you changed them. Not `OK` →
stop and report; do not improvise. Verify: trees byte-identical to the commit; installed version = manifest on
payobook, payobook_template, p0clone, rize, sudima; no new ERROR/Traceback; sites answer 200. Never type or store a
password; the architect does the live browser check.

## 7. Report back (final message + `SHELLMOVE_P2_REPORT.md`, committed)

Commits; tests before/after per module with any non-baseline failure named; the comparison result (how many
elements, which differences, each mapped to A1–A6 or fixed); lines removed from `new_hire_studio.js/xml/scss`;
shell additions if any; every deviation and why; verified by running versus not; release result line; what P3
(Workforce setup, which the owner has allowed to adopt the standard look) should know.
