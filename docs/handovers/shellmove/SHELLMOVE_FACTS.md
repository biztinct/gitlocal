# SHELLMOVE — facts for moving Add employee and Workforce setup onto `pb_guided_studio`

Read-only study, worktree `gitlocal-worktrees/shellmove` (branch `shellmove` = origin/19.1 @ `27099d9e8`), 2026-12-01.
Every fact below was read at the cited line unless marked **NOT VERIFIED**. Paths are repo-relative.
Abbreviations: **GS** = `pb_guided_studio` (prefix `pbgs-`), **NH** = `pb_new_hire` (Add employee, `pbnh-`),
**WS** = `pb_workforce_setup` (Workforce setup, `pbws-`), **LP** = `pb_leave_setup` policy studio (`pblp-`, GS's only user).
White-label rule applies to every new user-visible string (no "Odoo").

---

## A. The shared shell today (`pb_guided_studio`)

### A.1 Module, assets, tests, i18n

| # | Fact | Where |
|---|---|---|
| S1 | Manifest: name "Payobook guided set-up shell", version `19.0.1.0.1`, `depends: ['web','pb_import_kit','pb_hub']`, no `auto_install`, `installable: True`. Created 2026-12-01 by LEAVEPOLICY P1 (`160e4855c`); 6 commits, last `48ad7a141` LEAVEFIX C 12-01 16:18 (side-column height). | `pb_guided_studio/__manifest__.py:2-16`; `git log -- pb_guided_studio` |
| S2 | One bundle, `web.assets_backend`, order: `scss/guided_studio.scss`, `js/icons.js`, `js/parts.js`, `js/guided_studio.js`, `xml/guided_studio.xml`. No frontend bundle, no unit-test bundle. | `__manifest__.py:7-14` |
| S3 | Tests: ONE file, 2 methods, class tagged `('post_install','-at_install','pb_leave_policy_studio')`. `test_22` = no "odoo" in any static source (after stripping technical tokens), no emoji, every `icon(`/`gsIcon(` name exists in `pb_import_kit/static/src/js/import_icons.js`, exact `_t` import, literal `_t` first arg, every `_t("…")` msgid in `i18n/pb_guided_studio.pot`. `test_23` = **the shell's XML text nodes and `_t` strings must not contain the words `leave`, `pay`, `employee`, `policy` (case-insensitive, whole word)**. | `pb_guided_studio/tests/test_static.py:13-48` |
| S4 | i18n: `.pot` + `vi_VN.po` + `id_ID.po`, 22 msgids each (135 lines each). Shell words: "%(done)s of %(total)s steps done", "Back", "Cancel", "Close", "Could not refresh", "Finish", "Next", "Not saved yet", "Not saved — retrying", "Optional, with defaults", "Required", "Retry", "Save and continue", "Saved", "Saving…", "Skip to the end", "Step %(n)s of %(m)s · %(group)s", "Steps", "Try it", "Usual choice" + manifest name/summary. | `pb_guided_studio/i18n/pb_guided_studio.pot:10-134` |
| S5 | `gsIcon(name,size=16)` = `ic()` from `@pb_import_kit/js/import_icons`, cached per `name:size` (one `markup()` per icon, LP12 flicker rule). | `static/src/js/icons.js:1-12` |

### A.2 Exports

| # | Export | Signature / props | Where |
|---|---|---|---|
| S6 | `useGuidedStudio(options)` hook | options: `steps` (array), `status(key)→{state,text}`, `locked?(key)`, `onLeaveStep?(currentKey)` (async; `false` cancels the move), `primary?()`, `backXmlid`, `beforeLeave?()`, `dirty?()`, `inactive?()` | `guided_studio.js:10-108` |
| S7 | `GuidedStudio` component, template `pb_guided_studio.Studio` | props `["studio","crumbs","backLabel","chip?","readonly?","readonlyAction?","loading?","slots?","nextDisabled?"]`; slots `default` (step body), `footer-extra`, `facts`, `example`, `overlay` | `guided_studio.js:110-123`; `guided_studio.xml:3-52` |
| S8 | `GsChoiceTiles` | `["options","value","onChange","usual?","disabled?"]`; option = `{value,title,line}` | `parts.js:6-9`, `xml:53-58` |
| S9 | `GsBigNumber` | `["label","value","suffix","onChange","disabled?","step?","error?"]` | `parts.js:10-13`, `xml:59-60` |
| S10 | `GsChecklist` | `["rows","onJump?"]`; row = `{kind:'ok'|'warn'|'bad', title, line?, jump?, step?}` | `parts.js:14-18`, `xml:61-64` |
| S11 | `GsExample` | `["title","busy?","failed?","onRetry?","slots?"]`; slots `inputs`, `default` | `parts.js:19-23`, `xml:65-69` |
| S12 | `GsYearStrip` (`months`), `GsSplitBar` (`parts:[{value,tone}]`), `GsDone` (`title,line,backLabel,openLabel,onBack,onOpen`) | | `parts.js:24-43`, `xml:70-72` |
| S13 | `gsIcon` | see S5 | `icons.js:6` |

### A.3 The studio object returned by the hook (what the shell owns)

| # | Member | Behaviour | Where |
|---|---|---|---|
| S14 | `state` | `useState({step, seen:{}, saved:"saved", moving:false, toast:"", dialog:null})`. `saved` ∈ `saved|saving|failed|unsaved`, **set by the host** (LP writes it, `policy_studio.js:114,214,223,235,251,283`). | `guided_studio.js:15` |
| S15 | initial step | `steps.find(s => s.key === router.current.step) \|\| steps[0]` — reads `?step=` **without checking that the URL's action is this action** and does **not** call `updateActionState` at setup (contrast WS4 ledger rule; NH `new_hire_studio.js:254-263,227-229`, WS `setup_studio.js:162-164,189-204`). | `guided_studio.js:14` |
| S16 | `current`, `index`, `count` | `count` = number of steps whose `status().state === "done"` | `:23-25` |
| S17 | `locked(key)` | `Boolean(options.locked?.(key))` | `:26` |
| S18 | `go(key)` | returns if unknown key, same key, locked, or `moving`; sets `moving=true`; awaits `onLeaveStep(current)` (=== `false` → stay); marks **the step being left** `seen[old]=true`; `select(key)`; `moving=false` in finally. Does NOT mark the destination seen; no "focus this field" argument. | `:27-36` |
| S19 | `select(key)` | sets step, `props.updateActionState({step})` of the **owner** component, then in `requestAnimationFrame`: `document.querySelector(".o_action_manager .pbgs")` → `scrollTo(0,0)` (instant) and focus `main h1` (preventScroll). | `:37-45` |
| S20 | `next`, `back`, `skipToEnd`, `primary`, `exit` | `primary()` = `options.primary()` else `next()`. `exit()` = `goBack(action,{xmlid: options.backXmlid})` (`pb_hub/static/src/js/hub_nav.js:182-190`: previous breadcrumb, else open xmlid). | `:46-50` |
| S21 | `ask(key, fn, args, apply)` | `fn(...args)` is a FUNCTION (not a model method name); late replies dropped per key; dropped after destroy; **no try/catch** — errors reject to the caller. | `:51-56` |
| S22 | `later(key, ms, fn)` | keyed debounce; all timers cleared `onWillDestroy`. | `:57-60, 102-106` |
| S23 | `toast(message)` | plain string only, 7000 ms, no kind/icon/action/undo/duration option. | `:61-64` |
| S24 | `confirm(title, line, label)` → Promise<bool> | one in-page dialog; resolves a pending one `false`; remembers and restores focus; first button focused on open. Buttons fixed: "Cancel" (plain) + `label` (primary). | `:65-77`; xml `:47-50` |
| S25 | leave guard | `useSetupAction({beforeLeave: () => options.beforeLeave?.() ?? true, beforeUnload: ev => dirty() ? preventDefault : …})` — **the wrapper drops any argument** the action service passes (NH relies on `{forceLeave}`, `new_hire_studio.js:1654`). | `:79-82` |
| S26 | keyboard | `useExternalListener(window,"keydown")` (bubble phase, **no root-containment check**). Skips `defaultPrevented`, `repeat`, `inactive()`. Dialog open: Esc = cancel, Tab/Shift+Tab trapped. Else `Alt+↓` = `primary()` (only if not last step), `Alt+↑` = `back()`, `Ctrl/⌘+Enter` = `primary()`. | `:83-101` |

### A.4 `GuidedStudio` template — DOM class tree (`guided_studio.xml:3-52`)

```
div.pbim.pbgs                                          (no t-ref; host cannot reach the root element)
├ header.pbgs-top                                      :5
│ ├ button.pbgs-btn.pbgs-btn--out.pbgs-btn--sm         back: icon('back') + props.backLabel → s.exit()       :6
│ ├ div.pbgs-crumb > (span.pbgs-crumb-path "X › ")* + b(last)   separator is TEXT inside the span (read aloud) :7
│ ├ span.pbgs-chip.is-{tone}                           props.chip {label,tone}                               :8
│ ├ span.pbgs-sp                                                                                             :9
│ ├ [!loading && !readonly] span.pbgs-saved.is-{saved}[aria-live=polite] (check icon when saved)            :11
│ │                         div.pbgs-prog > b(progress) + div.pbgs-bar > i[style=width]  (no role=progressbar) :12
│ │                         button.pbgs-btn.pbgs-btn--sm "Skip to the end" (zap) hidden on last step,
│ │                           disabled = s.locked(lastKey)                                                   :13
│ └ button.pbgs-btn.pbgs-btn--pri  props.readonlyAction {label,icon,onClick}                                 :15
├ [loading] div.pbgs-work[aria-busy] > div.pbgs-skeleton ×3  (three 240px grey blocks)                       :17
├ [else] div.pbgs-work                                                                                       :18
│ ├ nav.pbgs-steps[aria-label="Steps"]                                                                       :19
│ │ ├ h3 (group label, printed when group changes; groups: required|optional|finish only)                   :21
│ │ └ button.pbgs-step.is-{state}[.is-cur][aria-current=step][disabled=locked||moving][title=lockHint]      :23-25
│ │     span.pbgs-dot (warn→triangleAlert 14 | done→check 14 | else index+1) + span.pbgs-step-t > b + small :26-27
│ ├ main.pbgs-stage                                                                                          :31
│ │ ├ div.pbgs-step-in[t-key=current.key]                                                                    :32
│ │ │ ├ div.pbgs-q > div.pbgs-eyebrow + h1[tabindex=-1](readonly ? title : heading) + p(lead, hidden readonly) :33
│ │ │ └ <slot default/>                                                                                      :34
│ │ └ div.pbgs-nav                                                                                           :36
│ │     button.pbgs-btn.pbgs-btn--ghost "Back" (icon back) if index>0 else span                              :37
│ │     button.pbgs-btn(.pbgs-btn--pri | --out if readonly) "Save and continue"/"Next" + arrowRight,
│ │       hidden on last step, disabled = moving || props.nextDisabled                                      :38-39
│ │     <slot footer-extra/>                                                                                 :40
│ └ aside.pbgs-side (no aria-label) > <slot facts/><slot example/>                                         :43
├ <slot overlay/>                                                                                            :45
├ [toast] div.pbgs-toast[role=status] text + button.pbgs-toast-x[aria-label=Close]                          :46
└ [dialog] div.pbgs-scrim > section.pbgs-dlg[role=alertdialog][aria-modal] h2+p+div.pbgs-nav(Cancel, label) :47-50
```

| # | Fact | Where |
|---|---|---|
| S27 | Step object fields the shell reads: `key`, `group` (`required|optional|finish`), `title`, `heading`, `lead`, `lockHint`. Group labels are fixed in the component (`Required`, `Optional, with defaults`, `Finish`); an unknown group renders an EMPTY `h3` and an eyebrow ending "· ". | `guided_studio.js:115-119`; xml `:21,33` |
| S28 | Eyebrow = `_t("Step %(n)s of %(m)s · %(group)s")`; progress = `_t("%(done)s of %(total)s steps done")`; saved words map `saved/saving/failed/unsaved`. | `guided_studio.js:118-122` |
| S29 | The shell has NO error/denied/empty card state, NO detailed skeleton, NO custom primary label/icon/busy, NO back-button label per step, NO keyboard hint, NO hide-Saved / hide-Skip option, NO custom back control (always a `pbgs-btn` with a fixed label; NH/WS use `HubBackChip`, which hides itself when there is no destination, `hub_nav.js:226-229`). | xml `:3-52` |

### A.5 SCSS (`guided_studio.scss`, 337 lines; everything under `.pbim.pbgs`)

| # | Fact | Where |
|---|---|---|
| S30 | Tokens: `--pbgs-ink var(--pbim-text,#1E1B2E)`, `-muted var(--pbim-muted,#64748B)`, `-faint #94A0B4`, `-line var(--pbim-line,#E2E8F0)`, `-line2 #EEF0F6`, `-canvas var(--pbim-bg,#F4F5FB)`, `-card var(--pbim-surface,#FFF)`, `-soft #FAFAFD`, `-p var(--pbim-primary,#5A4BB0)`, `-p-h`, `-p-soft`, `-p-light`, `-p-dark #241F52`, `-ok`, `-ok-soft (fallback #E4F3EA)`, `-warn #B45309`, `-warn-soft #FDF1DD`, `-err`, `-err-soft`, `-teal #0F8B8D`, `-teal-soft #E0F2F2`, `-r 14px`, `-shadow 0 1px 2px rgba(30,27,46,.05),0 8px 24px rgba(30,27,46,.06)`, `-display 'Manrope','Inter',system-ui`. | `:1-25` |
| S31 | Because every root also carries `.pbim`, the `--pbim-*` values from `pb_import_kit` always win over the fallbacks: ink **#1B1733**, canvas **#F5F6FA**, ok-soft **#E3F2E9** (`pb_import_kit/static/src/scss/import_tokens.scss:24,28,33,70-77`, emitted on `.pbim` at `import_kit.scss:55-56`). Theme modules overriding `--pbim-*`: NOT VERIFIED. | as cited |
| S32 | Root: `height:100%; overflow-y:auto; overflow-x:hidden; background canvas; 14px/1.5; antialiased`; `:focus-visible` 2px primary outline; h1-h3 display face, `-.02em`, `text-wrap:balance`; `h1:focus{outline:none}`. | `:27-45` |
| S33 | Top bar: sticky top 0, z 20, white, 1px bottom line, flex gap 12, wrap, padding 10px 20px, min-height 52. Crumb 13px muted, last part 15px display ink nowrap. Progress 13px; bar 110×6px, radius 9, green fill, `transition width .4s`. | `:48-60` |
| S34 | Buttons: radius 10, padding 8×14, 600 13.5px; `--pri` primary/white; `--out` primary text + light border; `--sm` 5×10 12.5px r8; `--ghost`; `--big` 12×20 15px r12; disabled opacity .45; svg 16px. `.pbgs-link` 600 12.5px underline. `.pbgs-spin` 15px ring. | `:63-84` |
| S35 | Grid: `.pbgs-work { grid-template-columns: 236px minmax(0,1fr) 328px; gap 20px; padding 20px; align-items:start }`; `.pbgs-work--one` single 640px centred, margin 40px auto. | `:87-91` |
| S36 | Rail: sticky top 72, column gap 2. h3 11px 600 .08em uppercase faint, padding 10px 10px 6px (first 0). Item: flex gap 11, r12, padding 9×10; hover `#ECEDF6`; current = white + shadow. Dot 26px, 700 12px, line2/muted; current primary/white; done ok-soft/ok; warn warn-soft/warn; `transition .25s`. Title 600 13.5px; status 12px/1.35 muted, warn amber, done green, soon faint. `.pbgs-step:disabled{opacity:.5}` (`:315`). | `:94-118` |
| S37 | Stage: column gap 16; `.pbgs-step-in` column gap 16 + `pbgs-rise .22s`; **`.pbgs-q { flex-direction:column; gap:3px; align-items:flex-start }`** (NH/WS: row/wrap, gap 16, align flex-end — the only difference in lines 1-178 from NH, see D); eyebrow 12px 600 primary .06em uppercase; h1 27px 800 lh 1.15 margin 2px 0 4px; lead muted max 62ch. `.pbgs-q-t` rule exists but the template never uses it. | `:121-127` |
| S38 | Cards/labels/nav: `.pbgs-card` white, 1px line, r14; `.pbgs-pad` 16×18; `.pbgs-lab` 11px uppercase faint; `.pbgs-nav` flex space-between gap 10 padding-top 4 wrap align center; `.pbgs-nav-k`/`.pbgs-kbd` rules exist (unused by the template). Chips defined twice: `--ok/--warn/--p/--teal` (`:139-148`) and `.is-ok/.is-primary/.is-warn` (`:273-276`; the template uses `is-{tone}`). Hints `:150-164`. Fields, toggle, choice tiles, big number, checklist `:167-178, 257-263, 277-298`. | as cited |
| S39 | Side: `.pbgs-side { sticky top 72; column gap 14; max-height calc(100vh - 88px - var(--pbgs-chrome-top,46px)); overflow-y auto; overscroll contain; scrollbar thin; padding-bottom 76px }` (LP30, LEAVEFIX C1). `--pbgs-chrome-top` is defined nowhere (fallback 46px always). | `:264-268` |
| S40 | Side-card parts: ring 58px with SVG stroke (`fill none; stroke ok; 6px; rotate -90deg; circle transition stroke-dasharray .24s`), inner `b` 48px primary, 800 16px, 3px white border, `pbgs-land .3s`; `.is-empty` grey. `.pbgs-pv-h` padding 14×16 bottom line2; `.pbgs-pv-nm` (label primary, name 800 17px, sub 12.5px); `.pbgs-pv-b` 14×16 column gap 14; `.pbgs-facts` grid auto/1fr gap 5×12 13px, value right 600 `pbgs-land .25s`, `.is-no` faint; `.pbgs-ready` `.is-y/.is-w/.is-n`. | `:179-205, 269` |
| S41 | Example card: `.pbgs-example` dark `--pbgs-p-dark`, white, r14, padding 16; h3 white 17px; label/small `#d8d3f2`; inputs grid minmax(110px,1fr); `.pbgs-dim{opacity:.5}`; year strip and split bar `:306-311`. | `:299-311` |
| S42 | Toast: fixed bottom `calc(28px + safe-area)`, centred `left:50%`, ink bg, r12, shadow, `pbgs-toast-in .2s`, max `100vw-32px`, 13.5px; `.is-error/.is-info` icon colours and `.pbgs-toast-b` action button styles exist but the template has neither icon nor action. Dialog: scrim rgba(16,18,46,.42) z 1060 grid centre; `.pbgs-dlg` min(440px,100%) r16 padding 20, h2 19px 800. Skeleton classes `.pbgs-skel*` exist (`:245-255`) but the template uses only `.pbgs-skeleton` (`:312`, 240px blocks). | `:218-255, 312` |
| S43 | Breakpoints: `@media (max-width:1179px)` grid `210px minmax(0,1fr)`; side static, `grid-column:2`, **itself a 2-column grid** (two cards side by side). `@media (max-width:759px)` one column, padding 12 gap 14; rail horizontal scroll strip (no card look per item), hides rail h3 + status line + crumb path + progress bar; h1 22px; buttons may wrap; **top bar becomes static**; grids/choices 1 column. Reduced motion: all animation/transition off + `scroll-behavior:auto`. | `:317-334` |
| S44 | **Bug: only two keyframes exist** (`pbgs-rise`: 6px + opacity 0→1; `pbgs-land`: opacity .5→1, `:336-337`). The sheet references `pbgs-fade` (chip `:148`, scrim `:238`), `pbgs-turn` (spinner `:82`), `pbgs-pulse` (skeleton `:245`), `pbgs-toast-in` (`:223`) — undefined, so the toast does not slide in, the scrim does not fade, skeletons do not pulse and **`.pbgs-spin` does not spin**. | as cited |

### A.6 Reference adoption — Leave policies (`pb_leave_setup`)

| # | Fact | Where |
|---|---|---|
| S45 | Manifest depends on `pb_guided_studio`; `auto_install False`; LP assets listed after GS by dependency order. | `pb_leave_setup/__manifest__.py:34-36,50-64,72` |
| S46 | Hook call: `useGuidedStudio({steps:policySteps(), status:key=>this.status(key), backXmlid:HOME, locked:key=>!this.id && key!=="who", onLeaveStep:()=>this.save(), primary:()=>this.primary(), beforeLeave:()=>this.beforeLeave(), dirty:()=>this.state.dirty && !!this.id, inactive:()=>!this.state.data \|\| this.state.changeOpen \|\| this.state.done})`. | `policy_studio.js:47-49` |
| S47 | Steps declared with `{key, group, title, heading, lead, lockHint}`, 8 steps (5 required, 2 optional, 1 finish). | `policy_words.js:24-43` |
| S48 | URL/resume is host-side: own `startStep` from `props.state.step` / context `pb_lp_step` / `router.current.step` only when the route's action is this action; after load `studio.select(...)` to the first warn step or "check"; then `updateActionState({edition, step})`. | `policy_studio.js:41-46, 272-294` |
| S49 | Host writes `studio.state.saved`, `studio.state.seen` (reset `:362`), calls `studio.select`, `go`, `next`, `index`, `later`, `ask` (wrapped in try/catch, `:338-344`), `toast`, `confirm` (leave guard `:254-260`, delete `:437`), `exit`. | `policy_studio.js:113-116, 155-160, 214-251, 349, 362-369, 405-447` |
| S50 | Template: failed and done states are rendered OUTSIDE `GuidedStudio` with their own `div.pbim.pbgs` root (no top bar); `GuidedStudio` gets `readonlyAction, studio, crumbs, backLabel, chip, readonly, loading, nextDisabled`; slots used: default (step bodies by `studio.current.key`), `overlay` (own date dialog `.pbgs-scrim > .pbgs-dlg[role=dialog]`), `facts` (ring card written by hand: SVG circle, `studio.count/7*100`), `example` (`PolicyExample` → `GsExample`). `footer-extra` unused. | `policy_studio.xml:17-133` |
| S51 | LP's own SCSS uses only `--pbgs-*` tokens and `pblp-` classes; two rules are scoped `.pbim.pbgs .pblp-publish` (`policy_studio.scss:37-47`). | `policy_studio.scss:1-55` |
| S52 | LEAVEPOLICY report: "Each adopting screen still supplies its field bindings, validation, draft persistence, resume point, recovery from conflicts and example calculation … compare their save and resume behavior … before moving the older screens." | `docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md:172-174` |
| S53 | Standard §9: "New guided screens use the shell; they do not copy it. The three older copies (`pbws-`, `pbnh-`, `pbu-fl-` Updates flow) stay as they are until a build has another reason to touch them … Never restyle a `pbgs-` class from a screen's stylesheet: add a modifier in the shell instead." | `docs/design/GUIDED_STUDIO_STANDARD.md:193-198` |

---

## B. Add employee shell (`pb_new_hire`, `pbnh-`)

### B.1 Shell vs step content

| Part | Files / lines | Verdict |
|---|---|---|
| Page chrome template `pb_new_hire.Studio` | `xml/new_hire_studio.xml:8-152` | SHELL |
| Old-door spinner `pb_new_hire.Door` | `xml:155-159` (used by `takeover.js`) | host |
| Step templates `StepWho … StepCheck`, `Drawer`, `DocRow`, `FieldErr` | `xml:162-1244` | STEP CONTENT (each one carries its own eyebrow/h1/lead, see B.3) |
| "The record so far" `pb_new_hire.RecordPanel` | `xml:1247-1331`, `js/record_panel.js` | SIDE CONTENT (host) |
| Shell JS in `NewHireStudio` | `js/new_hire_studio.js:97-107` (steps), `127-251` (setup), `254-263` (URL), `281-309` (draft store), `437-453` (ask/later), `1311-1500` (status, progress, go, focus, keys, primary), `1654-1703` (leave guard, dialog, toast), `1705-1706` | SHELL logic mixed with host logic in one 1,718-line class |
| Everything else in `new_hire_studio.js` (load, pickTeam, refresh*, send, withdraw, again …), `step_*.js`, `studio_util.js` | | HOST / STEP CONTENT |

### B.2 Chrome DOM class tree (`new_hire_studio.xml:8-152`)

```
div.pbim.pbnh[t-ref=root]                                                                         :9
├ header.pbnh-top                                                                                 :10
│ ├ HubBackChip back=hubBack(props) tone='light'  (.pbhub-back.pbhub-back--lite, "Back to <crumb>") :11
│ ├ div.pbnh-crumb > span.pbnh-crumb-path "People" + span.pbnh-crumb-sep.pbnh-crumb-path[aria-hidden] "›"
│ │                  + "Employees" + sep + b "Add employee"   (static XML text)                   :12-16
│ ├ span.pbnh-sp                                                                                  :17
│ ├ [data && !loading] div.pbnh-prog > b.pbnh-num(progressLine)
│ │                     + div.pbnh-bar[role=progressbar][aria-valuemin/max/now] > i[style]        :18-23
│ └ [data && !loading && step!=='check' && !result] button.pbnh-btn.pbnh-btn--sm[type=button]
│       disabled=!ready, title=skipTitle, icon('zap',15) "Skip to the end"                        :24-27
├ [nh.loading] div.pbnh-work[aria-busy]  rail skeleton (pbnh-skel-h + 7 × pbnh-skel-step), stage skeleton
│      (eyebrow/title/text + card of 4 fields), side skeleton (ring + line)                       :31-45
├ [nh.denied] div.pbnh-work.pbnh-work--one > div.pbnh-card.pbnh-fail[role=alert] lock icon,
│      "Adding people is for HR", server sentence, "Back to Employees"                            :48-57
├ [!nh.data] …pbnh-work--one > pbnh-fail: "The screen could not be loaded.", Try again, Back       :60-70
├ [noTeams] …pbnh-work--one > pbnh-fail: "Add a team first", Add a team, Back                      :73-83
└ [else] div.pbnh-work                                                                            :85
  ├ nav.pbnh-steps[aria-label=Steps][data-coach=nh-rail]                                          :86
  │   h3 "Required" (n=1) / "Optional, with defaults" (n=4) / "Finish" (n=7)  — hard-coded by n   :88-90
  │   button[type=button].pbnh-step.is-{state}[.is-cur] (stepClass) [aria-current=step] → go(key) :91-92
  │     span.pbnh-dot (done→check 14 | else step.n — NO warn icon) + span.pbnh-step-t > b + small :93-97
  ├ main.pbnh-stage                                                                               :102
  │   <StepX api=api/> by nh.step (each renders div.pbnh-step-in > div.pbnh-q … itself)            :103-110
  │   [!result] div.pbnh-nav                                                                      :111
  │     button.pbnh-btn.pbnh-btn--ghost (icon back + PREVIOUS STEP TITLE) | span                  :112-115
  │     [nextStep] span.pbnh-nav-r[style=inline-flex gap 12] > span.pbnh-nav-k[aria-hidden]
  │         (span.pbnh-kbd "Ctrl" + span.pbnh-kbd "Enter") + button.pbnh-btn.pbnh-btn--pri
  │         (current.next = "Next: role and place" … + arrowRight)                               :116-121
  └ aside.pbnh-card.pbnh-pv[aria-label="The record so far"][data-coach=nh-record] > RecordPanel   :125-127
├ [nh.dialog] div.pbnh-scrim (click on scrim = cancel) > div.pbnh-dlg[role=alertdialog][aria-modal]
│     [aria-labelledby=pbnh-dlg-t][tabindex=-1] h2#pbnh-dlg-t + p + div.pbnh-dlg-b
│     > button.pbnh-btn (ok, e.g. "Leave") + button.pbnh-btn.pbnh-btn--pri[autofocus] (cancel, "Stay here") :131-140
└ div.pbnh-toast-slot[role=status][aria-live=polite] (always present)
    > [nh.toast] div.pbnh-toast.is-{kind}[t-key=id] > span.pbnh-toast-ic(icon) + span(msg)
      + [action] button.pbnh-toast-b(label) + button.pbnh-toast-x[aria-label][title=Close]        :143-150
```

### B.3 Behaviour (JS)

| # | Concern | Fact | Where |
|---|---|---|---|
| S54 | Steps | `{key, n, req?, title, next}` × 7: who, role, pay (req) · sched, docs, welcome · check. `STEP_KEYS` duplicate list. | `new_hire_studio.js:38, 97-107` |
| S55 | Stage header | NOT in the shell: every step template writes `div.pbnh-step-in > div.pbnh-q > div.pbnh-q-t > div.pbnh-eyebrow + h1[tabindex=-1] + p`. Eyebrows are literal text: "Step 1 of 7 · required" … "Step 4 of 7 · optional" … "Step 7 of 7" (no group). Headings are often computed (`t-esc="heading"`). Leads are long (one or two sentences). Extra right-side items inside `.pbnh-q`: teal chip (StepSched `xml:690`), two preset buttons (StepDocs `xml:872-875`). StepCheck swaps the whole header for a done card after Send (`xml:1141-1160`). StepSoon computes "Step %s of 7 · optional" (`step_soon.js:30`). | `xml:168-175, 270-277, 481-488, 662-666, 683-691, 865-876, 987-994, 1139-1207` |
| S56 | Rail status | `status(key)` worked out client-side from the draft (who/role/pay/sched/docs/welcome/check; `soon` for `SOON=[]`). Several steps are `todo` "Suggested. Check it" until `nh.seen[key]`. | `:1311-1381` |
| S57 | Seen rule | `seen` starts `{who:true}`; `go()` marks BOTH the step left and the destination seen (`:1404-1407`); persisted. pb_joining marks all six seen after bringing a joining (`pb_joining/static/src/js/studio_joining.js:49-50`). | as cited |
| S58 | Progress | `doneCount` = steps with state done; line `_t("%(done)s of %(total)s steps done")`; bar style width %. | `:1386-1394` |
| S59 | Navigation | `go(key, field=false)`: refuses only if `nh.moving` (never set true anywhere — grep) or unknown key; no async leave hook (nothing is saved before Send); `updateActionState({step})`; `persist()`; `root.el.scrollTo({top:0, behavior: smooth unless reduced motion})`; `field` → `focusAfter` (focus `#pbnh-f-<field>` + scrollIntoView center). `next()`; `skipToEnd()` only when `ready` (3 required steps), goes to "check". `primary()` = send on check, else next; no-op after result. | `:1399-1426, 1490-1500` |
| S60 | Locking | No step is ever locked or disabled in the rail. Only "Skip to the end" is gated (`disabled=!ready`, title "Go straight to Check and add" / "Finish the three required steps first"). | `xml:24-27`; `:1706` |
| S61 | Focus | `useEffect` on `[nh.step, !!nh.result]` → `focusHeading`: rAF, then `#pbnh-f-<focusAfter>` or `.pbnh-stage h1` (on change only; first mount focuses the first empty field "name", `:403-405`). Dialog: `useEffect` focuses `.pbnh-dlg .pbnh-btn--pri` ("Stay here"). | `:237-246, 1430-1449` |
| S62 | Keyboard | window keydown **capture**; Esc closes dialog (stopPropagation); ignored while dialog/loading/no data or target outside root; `Ctrl/⌘+Enter` = primary; **plain Enter in a text input moves to the next visible input/select of `.pbnh-stage`, or runs primary on the last one** (not inside `.pbnh-pick`). No Alt+arrows. On-screen hint `Ctrl Enter` beside the primary. | `:234, 1452-1488`; `xml:117` |
| S63 | Leave guard | `useSetupAction({beforeLeave: opts => this.beforeLeave(opts)})`; leaves silently if `forceLeave`, after Send, or no name typed; else in-page dialog "Leave without adding %s?" / "Nothing has been sent yet. If you leave, what you typed here is cleared." / ok "Leave" / cancel "Stay here"; on Leave clears the stored draft. No `beforeUnload` (draft survives reload via storage). | `:230, 1654-1678` |
| S64 | Dialog API | `ask_({title, body, ok, cancel})` → Promise; `closeDialog(answer)`. Also used by pb_joining (`studio_joining.js:24-25`, "Keep your unsent hire?"). | `:1669-1678` |
| S65 | Save indicator | None. Nothing is saved before Send (manifest description `__manifest__.py:39-44`; class doc `:11-17`). | — |
| S66 | Draft / resume | `sessionStorage` key `pb_nh_draft:<company>:<user>` holds `{draft, auto, touched, seen, step, fromOffer}`; restored in `load()` with a toast "Your unsent hire was kept…" + action "Start again"; step restored only when the URL did not ask for one. Last country `pb_nh_country:<company>:<user>`. | `:277-331, 357-373` |
| S67 | URL | `initialStep()` accepts `router.current.step` only when `cur.action` matches this action's id/xml_id/path/`ACTION_XMLID`, else context `pb_nh_step`; setup calls `updateActionState({step})` when a step was asked (WS4). | `:227-229, 254-263` |
| S68 | ask / later | `ask(key, methodName, args, apply(res, err))` calls `this.orm.silent.call(MODEL, methodName, args)`; errors go to `apply(null, e)`; latest-wins per key. `later(key, ms, fn)` keyed debounce; timers cleared `onWillUnmount`. | `:437-453, 247-250` |
| S69 | Toast | `toast(msg, {kind:'ok'|'error'|'info', action:{label, run}, ms})`, 7000 ms default, icon by kind (`checkCircle`/`triangleAlert`/`info`), action button, close. | `:40, 1681-1703` |
| S70 | Error / empty | denied, load error, no teams → own cards inside the page with the top bar still drawn. | `xml:48-83` |
| S71 | Side card | ONE white card (`aside.pbnh-card.pbnh-pv`) that holds ring + name + facts + "Payroll-ready" + "Who does what" split + "Paid by" + the dark payslip example (`.pbnh-pvo`) inside it. Ring = CSS `conic-gradient` driven by `--v:<0-100>` (`record_panel.js:45-52`), not SVG. `record_panel.js:24` finds the scroll container with `el.closest(".pbnh-pv")`. | `xml:1247-1331`; `record_panel.js:16-52` |
| S72 | Host DOM lookups of shell classes | `.pbnh-dlg .pbnh-btn--pri` (`:244`), `.pbnh-stage h1` (`:1446`), `.pbnh-stage` (`:1478`), `.pbnh-pick` (`:1476`, step content), `#pbnh-f-*` ids (`:1437`), `.pbnh-pv` (`record_panel.js:24`). `this.root` (t-ref) used for scroll, focus, contains-check (`:131, 1411, 1431, 1454-1467, 1549`). | as cited |

### B.4 SCSS (`new_hire_studio.scss`, 787 lines)

| # | Fact | Where |
|---|---|---|
| S73 | Header comment: "The shell … is cloned from the Workforce setup studio with the prefix `pbnh-`". GS was in turn cloned from NH: with `pbnh→pbgs` substituted, NH lines 11-194 equal GS lines 1-178 except `.pbgs-q` (S37) and NH's extra select-arrow rule (`:187-192`). | `:1-9`; diff |
| S74 | Shell-level `pbnh-` classes (chrome + shared parts): `pbnh` (root), `pbnh-num, -sp, -sr, -top, -crumb, -crumb-path, -crumb-sep, -prog, -bar, -btn(+--pri/--out/--sm/--ghost/--big), -link, -spin(--p), -work(--one), -steps, -step(.is-cur/.is-done/.is-warn/.is-soon), -dot, -step-t, -stage, -step-in, -q, -q-t, -eyebrow, -card, -pad, -col, -nav, -nav-r, -nav-k, -kbd, -chip(--ok/--warn/--p/--teal), -hint(--warn/--err/--quiet), -hint-t, -pv, -pv-h, -ring(.is-empty), -pv-nm, -pv-b, -facts, -ready, -lab, -fail, -fail-ic, -fail-b, -toast-slot, -toast(.is-error/.is-info), -toast-ic, -toast-b, -toast-x, -scrim, -dlg, -dlg-b, -skel*`. | `:11-176, 571-601, 687-732` |
| S75 | Side card: `.pbnh-pv { sticky top 72; column; overflow hidden; max-height calc(100vh - 88px); overflow-y auto; scrollbar thin; overscroll contain }` (the pre-LP30 height: no 46px app-bar allowance, no 76px bottom room). | `:571-576` |
| S76 | Breakpoints: `max-width:1180px` → grid `210px 1fr`, side static in column 2 (single card), toast bottom 92px. `max-width:820px` → top padding 10×16; one column padding 16 gap 14; rail = horizontal strip, **each item a white card with 1px border**, hides h3 and status line; h1 22px; progress bar hidden; Ctrl/Enter hint hidden. `max-width:600px` → crumb path hidden + 16 step-content rules. Top bar stays sticky at all widths. Reduced motion: animation/transition off. | `:735-775` |
| S77 | Keyframes defined: `pbnh-rise` (8px, opacity .3→1), `pbnh-land` (4px, opacity 0→1), `pbnh-open`, `pbnh-fade`, `pbnh-turn`, `pbnh-pulse`, `pbnh-shimmer`, `pbnh-pop`, `pbnh-slide`, `pbnh-toast-in`. | `:778-787` |
| S78 | `.pbnh-scrim.pbnh-scrim--side` (step 5 drawer) needs the doubled selector because `.pbnh-scrim` is defined later (NH33). | `:515`; `NEWHIRE_LEDGER.md:179-181` |

### B.5 Every reference to `pbnh` outside `pb_new_hire`

| # | Module / file:line | What it relies on | Shell-level? |
|---|---|---|---|
| S79 | `pb_joining/static/src/js/studio_patch.js:4-28` | imports `NewHireStudio`, `StepDocs`; patches `NewHireStudio.prototype.openOfferDoor` (calls `this.go("docs")`, sets `this.api.openJoiningPaperSettings`) | relies on prototype method `go` |
| S80 | `pb_joining/static/src/js/studio_joining.js:4-74` | patches `NewHireStudio.prototype`: `sendDraft`, `refreshDocs` (uses `this.later("docs",150,…)` and **`this.ask("docs","details_options",[…],data=>…)` — NH signature with a model-method NAME**), `openOfferDoor` (uses **`this.ask_({title, body, ok, cancel})`**, `this.again()`), `bringAcross`, `bringJoining` (uses `this.toast(msg,{kind:"error"})`, `this.patch`, `this.pickTeam`, `this.nh.seen[k]=true`, `await this.go(key)`, `this.persist()`), **`status(key)` override** (rewrites rail lines). Patches `StepDocs.prototype` `options`, `rowSub`. Also pushes `"joining"` into `DOC_CHOICES` from `studio_util`. | **YES** — these method names/signatures (`go`, `status`, `ask`, `later`, `ask_`, `toast`, `persist`, `nh.seen`) must stay on the NH prototype |
| S81 | `pb_joining/static/src/xml/studio.xml:2-18` | `t-inherit` extensions of `pb_new_hire.DocRow` (xpath `hasclass('pbnh-row-t')`), `pb_new_hire.StepWho` (xpath `hasclass('pbnh-cand-chips')`), `pb_new_hire.StepCheck` (xpath `p[@t-esc='doneLine']`); adds `pbnh-col`, `pbnh-chip`, `pbnh-chip--teal/--warn` | step content only |
| S82 | `pb_joining/static/src/scss/joining_page.scss:81-83` | `var(--pbnh-teal/-warn/-p …, <fallback>)` in the FRONTEND joining page (no `.pbnh` ancestor there → fallbacks always used) | no |
| S83 | `pb_pay_builder/static/src/scss/pay_builder.scss:1-7` | `.pbpb-block` DEFINES its own `--pbnh-*` variables, then uses them (`:13-145`); `:158-167` `var(--pbnh-*, fallback)` in modal bodies | no (self-contained) |
| S84 | `pb_pay_builder/static/src/xml/pay_builder.xml:17,20` | when `props.home === 'studio'` the wage input id is **`pbnh-f-wage`** — the target of NH's `#pbnh-f-<field>` focus (`new_hire_studio.js:1437`) | ties to NH focus helper |
| S85 | `pb_pay_builder/static/src/js/pay_builder.js:210` | animates `var(--pbnh-p-soft)` (defined on `.pbpb-block`, S83) | no |
| S86 | `pb_pay_package/static/src/scss/build_total.scss:116` | `.pbpb-offer { background: var(--pbnh-soft, #FAFAFD) }` in a dialog body (fallback used) | no |
| S87 | `pb_learn/static/src/anchors.json:2196-2280` + `:2623` (`scan.templates = ['pb_new_hire/static/src/xml/new_hire_studio.xml']`) | 13 anchors registered with `file: pb_new_hire/static/src/xml/new_hire_studio.xml`, incl. shell-level **`nh-rail`** (`xml:86`) and **`nh-record`** (`xml:125`). `pb_learn/tests/test_anchor_registry.py:116-154` fails if a registered key is not in that exact file as `data-coach="key"`, or as the literal substring `coach="'key'"`, or via `<attribute name="data-coach">key</attribute>`; `test_05` (`:231-251`) fails on unregistered anchors in scanned files. | **YES** for `nh-rail`, `nh-record` |
| S88 | `pb_updates/static/src/js/updates_flow.js:264`; `pb_joining/models/studio.py:17`; `pb_joining/static/src/js/joining_board.js:14` | open the studio by xmlid `pb_new_hire.action_new_hire_studio` | no |
| S89 | Docs tooling (`docs/handovers/newhire/p5b…p8/*`, `docs/handovers/wfsetup/p*/*`, `docs/tutorial_poc`) — no script references `pbnh`/`pbws`. Tours: no `web_tour` registration in NH/WS/GS/LP/pb_joining. | grep (no hits) |

### B.6 Tests and catalogues in `pb_new_hire` touching the shell

| # | Fact | Where |
|---|---|---|
| S90 | 182 test methods in 13 files (matches LEAVEPOLICY report "Add employee 182", `LEAVEPOLICY_REPORT.md:236,242`). No test asserts any `pbnh-` class or DOM. | `pb_new_hire/tests/` |
| S91 | `test_static.py` (tag `newhire`): S1 no vendor word in `static/ views/ data/` js/xml/scss; S2 every `ic(`/`icon(` name exists (scans only this module's files); S3 no emoji; S4 exact `_t` import; **S6 ≥ 300 `_t("…")` calls in this module's JS (now 418) and every one in `pb_new_hire.pot`**; S5 action tag `pb_new_hire_studio` registered in `new_hire_studio.js` and `takeover.js` registers `pb_onboard_wizard` with `NewHireDoor, { force: true }`. | `test_static.py:44-125` |
| S92 | `test_p5a.py:84-110` T2: no vendor word in the `.pot`, both `.po`, Python, mail template, welcome page. | as cited |
| S93 | Catalogue overlap with GS (vi_VN / id_ID msgstr): "Skip to the end" GS `Chuyển đến bước cuối` / `Ke langkah terakhir` vs NH `Đến bước cuối` / `Lewati ke akhir`; "Optional, with defaults" GS `Tùy chọn, có giá trị mặc định` / `Opsional, dengan nilai awal` vs NH `Không bắt buộc, có giá trị mặc định` / `Opsional, dengan nilai bawaan`. Same: Required, Finish, Steps, Cancel, Close, progress line. Which catalogue a shared-template string uses at runtime: NOT VERIFIED. | `pb_*/i18n/*.po` (script compare) |

---

## C. Workforce setup shell (`pb_workforce_setup`, `pbws-`)

### C.1 Chrome DOM class tree (`xml/setup_studio.xml:8-124`)

```
div.pbim.pbws[t-ref=root]                                                                         :9
├ header.pbws-top                                                                                 :10
│ ├ HubBackChip back tone='light'                                                                 :11
│ ├ div.pbws-crumb > b "Workforce setup" + span.pbws-crumb-co (company name; "·" via ::before)     :12-15
│ ├ span.pbws-sp                                                                                  :16
│ ├ [data] div.pbws-prog > b.pbws-num + div.pbws-bar[role=progressbar][aria-value*] > i           :17-22
│ └ [menu.can_switch] div.pbws-menu > button.pbws-btn.pbws-btn--sm.pbws-btn--ghost.pbws-menu-btn[aria-haspopup]
│      (ellipsis) + div.pbws-card.pbws-menu-pop[role=menu] (Grouped tabs / Classic menu radio)    :23-36
│   (no Skip to the end, no Saved)
├ [loading] div.pbws-work[aria-busy] rail/stage/side skeletons (pbws-skel-*)                      :40-54
├ [!data] div.pbws-work.pbws-work--error > div.pbws-card.pbws-fail[role=alert] + Try again        :57-64
└ [else] div.pbws-work                                                                            :66
  ├ nav.pbws-steps[aria-label="Setup steps"] > h3 "Set up in this order" (ONE heading, no groups)  :67-68
  │   button[type=button].pbws-step.is-{state}[.is-cur][aria-current] → go(key)                   :69-71
  │     span.pbws-dot (done→check | n — no warn icon) + span.pbws-step-t > b + small              :72-76
  ├ main.pbws-stage > <StepX studio=api data=data …/>                                             :80-87
  │   div.pbws-nav: ghost back (icon + PREVIOUS STEP TITLE) | span;
  │     primary = confirmShown ? "These rules are right. Confirm"/"Confirm the new version" (spinner while confirming)
  │             : bar ? bar.label/bar.icon (spinner while bar.busy)  [steps set it via api.setBar]
  │             : nextStep ? current.next ("Next: build the working week" …)                      :88-106
  └ aside.pbws-card.pbws-pv[aria-label="See it on a real person"] > PreviewPanel                    :109-111
└ div.pbws-toast-slot[role=status][aria-live] > div.pbws-toast.is-{kind}[style=left:<stage centre>px]
     icon + span.pbws-toast-t + [undo] button.pbws-toast-b "Undo" + close                         :115-122
```
Step headers are inside each step template: `div.pbws-q > div.pbws-q-t > div.pbws-eyebrow "Step n of 7"` (no group) + `h1` **without tabindex** + `p`; read-only note `pb_workforce_setup.ReadOnly` inside `.pbws-q-t` (`xml:131-133,137-143`). Headers at `xml:137-143, 269-272, 402-405, 667-670, 911-914, 1028-1031, 1173-1176`; done state `xml:1160`.

### C.2 Behaviour

| # | Concern | Fact | Where |
|---|---|---|---|
| S94 | Steps | `{key, n, title, icon, next}` × 7 (shifts, weeks, people, rules, holidays, clocks, live); `icon` is never rendered (no template reads it). `test_p5a.py:62-63` greps `key: "x", n: \d` in `setup_studio.js` and expects exactly 7. | `setup_studio.js:33, 42-52` |
| S95 | Rail status | from the server: `data.steps[]` `{key, state, text}`; default `{state:"todo", text:""}`. | `:488-490` |
| S96 | Landing / URL | `initialStep()`: `router.current.step` when action matches, else context `pb_wfs_step`, `pb_setup_step`, `SECTION_STEP[pb_workspace_section]`; no asked step → after first load, first not-done step or "live" (`landingStep`). `updateActionState` at setup when asked (WS4). | `:162-164, 189-211, 221-224` |
| S97 | Navigation | `go(key)`: returns if same step or `moving`; `moving=true`; awaits EVERY registered guard (`api.addGuard`, a `Set`; shifts/weeks/rules flush unsaved edits, `step_shifts.js:46`, `step_weeks.js:61`, `step_rules.js:51`) — a falsy result stays; sets step; `updateActionState`; `root.el.scrollTo({top:0, behavior: api.motion})`. Rail buttons are NOT disabled while moving. No skip, no lock, no seen. | `:305-327` |
| S98 | Primary | Not a single `primary()`: step 4 shows Confirm (via `api.onConfirm`), steps set `api.setBar(key,{label,icon,run,busy})`, else next step. | `:133-152, 461-482`; xml `:93-105` |
| S99 | Keyboard | Only Esc for the "…" menu (capture). No Ctrl+Enter, no Alt+arrows, no Enter-to-next-field, no heading focus after a step change. Step 3 has its own window keydown (capture) for Ctrl/⌘+A (`step_people.js:73,425`). | `:173, 428-435` |
| S100 | Leave guard | None (`useSetupAction` not imported); unsaved step edits are flushed by the step guards only on a step change. | `setup_studio.js:16-30` |
| S101 | Save indicator | None. Every step saves to the server itself; studio `refresh()` re-loads with a sequence guard. | `:242-259` |
| S102 | Toast | `toast(msg,{kind, undo:{method,args,kind}, ms})`, 8000 ms; positioned at the stage's horizontal centre (`stageCentre()`, re-placed on resize); the ONE undo path `onToastUndo` calls the model, reloads the step (`registerReload`) and data, then toasts the summary (WS48). | `:40, 337-418` |
| S103 | Data | one `load(personId)`; `refresh()` merges; `setPerson` fetches one person's week; `put/drop` list rows; `api` object handed to steps as prop `studio` (at least 70 calls of `go/addGuard/setBar/onConfirm/toast/registerReload/goFiltered/refresh` across 7 step files + preview). | `:96-158, 214-302` |
| S104 | Admin menu | top-bar "…" menu writes `set_workforce_menu` and toasts. | `:420-456` |

### C.3 SCSS (`setup_studio.scss`, 941 lines) — shell parts

| # | Fact | Where |
|---|---|---|
| S105 | Tokens: same names as GS minus `--soft`, `--teal`, `--teal-soft`; plus `--c` (shift colour). Fallback literals differ (ink `#1B1733`, canvas `#F5F6FA`, ok-soft `#E3F2E9`) but are inert (S31). No `h1:focus` and no `.pbws-sr` rule. | `:16-56` |
| S106 | Top: gap **14**; crumb `align-items:baseline; gap 8; no wrap`; `.pbws-crumb-co` ellipsis; progress bar **120px**. | `:67-78, 98-99` |
| S107 | Buttons: same as GS except `--pri:hover` keeps no explicit `color:#fff`; extra `--danger`, `--danger-solid`; big button is `--lg` (`:722`); `.pbws-link` 700 weight, no 12.5px size. Spinner `:477`, `--p` `:745`. | `:102-121` |
| S108 | Grid **`232px minmax(0,1fr) 320px`**, gap 20, padding 20; error variant `.pbws-work--error`. | `:124-128` |
| S109 | Rail: same as GS except h3 padding `0 10px 8px` (no line-height 1.4); status `small` without `overflow-wrap`; no `.is-soon`. | `:131-155` |
| S110 | Stage: `.pbws-q` row/wrap gap 16 align flex-end (= NH); eyebrow/h1/lead same sizes as GS; **no `.pbws-step-in`, no step-change animation**; `.pbws-nav` has no `align-items:center`. | `:158-167` |
| S111 | Side `.pbws-pv`: sticky top 72, column, **no max-height / no own scroll**; header is a person picker; dark `.pbws-pvo` (min-height 172) inside the white card with two sliders above it. | `:781-844` |
| S112 | Toast: bottom **92px** (above step 3's bulk bar), 158px at ≤1180; ≤600 `left:50% !important`. Scrim is a right-hand DRAWER (`display:flex; justify-content:flex-end`), not a centred dialog. | `:424-437, 760-778, 865, 914` |
| S113 | Breakpoints `1180 / 1040 / 820 / 600` (same rail-strip + side-in-column-2 pattern as NH; strip items are white bordered cards). Keyframes `pbws-rise/open/fade/rise-bar/slide/turn/pulse/pop/glow/toast-in`. | `:862-941` |

### C.4 References outside the module, tests

| # | Fact | Where |
|---|---|---|
| S114 | No file outside `pb_workforce_setup` uses a `pbws-` class or imports its JS. Openers: `pb_settings/static/src/js/workspace_settings.js:143-144` (xmlid + `pb_wfs_step:"clocks"`), NH `SETUP_XMLID` string (`new_hire_studio.js:43`). | grep |
| S115 | 100 test methods in 10 files; no test asserts a `pbws-` class. Static gates: `test_static.py:90-97` (tag `pb_workforce_setup_studio` registered in `setup_studio.js`, old tag not added there); `test_p5a.py:47-65` (takeover registrations, 7 step keys in `setup_studio.js` by regex `key: "([a-z]+)", n: \d`); `test_p5a.py:89-116` (`.pot` > 300 ids, every `.po` row translated, placeholders equal, three loading markers); `test_p5a.py:119-135` (no `_t(...) +` gluing in any JS file of the module; no value glued after a word in `setup_studio.xml`). | as cited |

---

## D. Side by side

Legend: **(i)** identical · **(ii)** cosmetic/behaviour drift a user could notice · **(iii)** capability the shell lacks — smallest generic addition named · **(iv)** host-specific, stays in the host.

| Concern | GS (`pbgs`) | NH (`pbnh`) | WS (`pbws`) | Class |
|---|---|---|---|---|
| Root, tokens, font, base type | S30-S32 | identical values (`:11-55`) | same effective values (S31); no `h1:focus` | (i) |
| Grid columns / gap / padding | 236 / 1fr / 328, gap 20, pad 20 | 236 / 1fr / 328, 20, 20 (`:97-100`) | **232 / 1fr / 320**, 20, 20 | NH (i); WS (ii) 4px+8px narrower → needs `gridClass`/modifier e.g. `.pbgs-work--narrow` or accept |
| Top bar box | sticky, gap 12, pad 10×20, min 52 | same | gap **14** | NH (i); WS (ii) |
| Back control | `pbgs-btn--out--sm` + fixed `backLabel`, `exit()` → `goBack({xmlid})`, always shown | `HubBackChip` "Back to <previous crumb>", hidden without destination | `HubBackChip` | (iii) slot `back` (or prop `backChip`) so hosts keep `HubBackChip` |
| Crumbs | `crumbs` array; " › " text inside span (read aloud) | static "People › Employees › Add employee", separators `aria-hidden` | "Workforce setup" + `·` company | (ii) a11y of separator; WS crumb shape (iii) slot `crumb` or `crumbs` + `crumbSub` |
| Status chip | `chip` prop | none | none | (i) optional |
| Saved indicator | always shown when !loading && !readonly | none (nothing saved before Send) | none | (iii) prop `showSaved` (default true) |
| Progress line + bar | `<b>` + 110px bar, no ARIA | `b.pbnh-num` + 110px bar `role=progressbar` + aria-value* | 120px bar + ARIA | NH (ii) a11y only → add ARIA in GS (improves LP too); WS (ii) 10px |
| Skip to the end | hidden on last step; disabled = last step locked; no title; icon 16 | hidden on check and after result; disabled = `!ready`; title explains; icon 15 | **absent** | (iii) props `skip:{disabled,title}` / `showSkip` |
| Admin "…" menu | — | — | top-bar menu | (iv) → (iii) slot `top-extra` |
| Rail headings | from `step.group` (3 fixed labels), printed on change | same 3 labels, hard-coded by n (vi/id wording differs, S93) | ONE heading "Set up in this order" | NH (i) en / (ii) vi,id; WS (iii) allow `groups` label map prop or `step.group` free label |
| Rail item | button (no `type`), dot 26, title + status | `type=button`, same CSS | same CSS; status no `overflow-wrap`; no `.is-soon` | (i) |
| Dot when warn | **triangleAlert icon** | number | number | (ii) visible: NH/WS show a number in an amber dot |
| Rail disabled | `locked(key) or moving` (opacity .5) | never | never (go waits on guards) | (ii) WS would dim the rail during each save; NH unaffected (no async leave) |
| Step object | `{key,group,title,heading,lead,lockHint}` | `{key,n,req,title,next}` | `{key,n,title,icon,next}` (test regex S94) | (iii)/(iv) map fields; keep WS literal `key: "x", n: N` |
| Stage header | shell renders eyebrow + h1 + lead from step object | each step template renders it (computed headings, chips/buttons beside, done card replaces it) | each step renders it; eyebrow without group; h1 no tabindex | (iii) prop `header:false` (or slot `header`) so the step keeps its own header; `.pbgs-q` is column vs NH/WS row (ii) if moved |
| Eyebrow words | "Step n of m · Required/Optional, with defaults/Finish" | "Step n of 7 · required/optional", last "Step 7 of 7" | "Step n of 7" | (ii) if the shell's eyebrow is used |
| Step-change motion | `.pbgs-step-in` keyed, `pbgs-rise` 6px opacity 0→1 .22s | `.pbnh-step-in` in each step, `pbnh-rise` 8px .3→1 .22s | none | NH (ii) subtle; WS (ii) gains a rise |
| Scroll + focus on step change | rAF: instant `scrollTo(0,0)` of `.o_action_manager .pbgs`, focus `main h1` | smooth scroll (reduced-motion aware), heading focus via `useEffect` after patch; field focus `#pbnh-f-x` | smooth scroll; no focus | (ii) instant vs smooth; (iii) `go(key, {focus})` field focus; ledgers NH34/WS50: rAF can run before OWL patches |
| Seen bookkeeping | marks the step LEFT | marks left AND destination (rail turns green on arrival) | none | (ii) NH ticks would appear one step later → (iii) option `markSeenOnEnter` or host keeps its own `seen` |
| Footer back | ghost "Back" | ghost + previous step's title | ghost + previous step's title | (ii) → (iii) `backLabel(step)`/step field `back` |
| Footer primary | "Save and continue"/"Next" + arrow; hidden on last; disabled `moving \|\| nextDisabled` | "Next: <next step>" (`step.next`) + arrow; hidden on last and after result | next / Confirm / step bar with icon + spinner + busy | (iii) per-step `next` label + slot `primary` (WS bar/confirm) |
| Keyboard hint | none | `Ctrl` `Enter` kbd beside primary (hidden ≤820) | none | (iii) prop `kbdHint` (classes `.pbgs-nav-k/.pbgs-kbd` already exist) |
| Ctrl/⌘+Enter | primary (window, bubble) | primary (capture, target inside root) | none | NH (i)-ish; WS gains it (ii) |
| Alt+↓/↑ | next/back | none | none | (ii) new shortcut for NH/WS (harmless) |
| Enter → next field | — | yes (`:1475-1487`) | — | (iv) keep in NH |
| Leave guard | `beforeLeave()` (args dropped) + `beforeUnload` when `dirty()` | `beforeLeave({forceLeave})`, no beforeUnload | none | (iii) pass args through to `options.beforeLeave(...args)` |
| Dialog | `confirm(title,line,label)`: Cancel + primary label; focus first; Tab trap; no `aria-labelledby`; scrim click does nothing | `ask_({title,body,ok,cancel})`: ok plain + **cancel primary autofocus**; Esc; scrim click cancels; labelledby | none (drawers are step content) | (iii) `confirm({title,line,ok,cancel,safe:'cancel'})` + labelledby; NH wording "Leave"/"Stay here" must stay in NH (GS test_23 forbids "leave") |
| Toast | string, 7 s, no icon/action, bottom 28px, live region mounted with the toast | kind icon + action + `ms`, 7 s, persistent live region, bottom 28 (92 at ≤1180) | kind + Undo + `ms`, 8 s, centred on stage, bottom 92 (158 at ≤1180) | (iii) `toast(msg,{kind,action,ms})` + persistent `.pbgs-toast-slot` + icon; WS stage-centring/offset (iii) prop `toastOffset` or (iv) |
| ask / later | `ask(key, fn, args, apply)`, throws | `ask(key, methodName, args, apply(res,err))`, never throws; pb_joining calls this form | own `seq` guards | (iv) keep NH's `ask` on the NH prototype (S80) |
| Loading | 3 grey 240px blocks | detailed 3-column skeleton | detailed skeleton | (ii) → (iii) slot `skeleton` or shell renders `.pbgs-skel*` |
| Error / denied / empty | none (LP renders outside, no top bar) | cards inside the page with top bar | error card with top bar | (iii) slot `state` (whole-work replacement) |
| Side column | `aside.pbgs-side` scroll column, 2 cards, max-height 100vh−88−46, pad-bottom 76 | `aside.pbnh-card.pbnh-pv` = ONE card, max-height 100vh−88, `aria-label` | one card, no max-height, `aria-label` | (ii) 46px/76px height change for NH; WS gains scroll; (iii) prop `asideLabel` |
| Side at ≤1179/1180 | side spans col 2 as 2-column grid | one card in col 2 | one card in col 2 | (ii) |
| Ring | SVG stroke, transition .24s, markup by host | conic-gradient `--v`, no transition | none | (iv) |
| Facts / ready rows | `.pbgs-facts/.pbgs-ready` | identical values `:592-601` (+ `.is-p` teal `:505`) | — | (i) |
| Example card | `GsExample`: separate dark card "Try it" | dark `.pbnh-pvo` INSIDE the record card, 4 states | dark `.pbws-pvo` inside card, sliders on white | (iv) |
| Done card | `GsDone` (36px tick) | StepCheck result card (60px pop tick, legs, many buttons) | step 7 done | (iv) |
| Breakpoints | 1179 / 759 | 1180 / 820 / 600 | 1180 / 1040 / 820 / 600 | (ii) layout changes between 760-820px and at exactly 1180px |
| Narrow rail strip | plain items, no border | each item white + border | white + border | (ii) |
| Top bar ≤759/820 | becomes static | stays sticky | stays sticky | (ii) |
| Reduced motion | off + `scroll-behavior:auto` | off | off | (i) |
| Missing keyframes | fade/turn/pulse/toast-in undefined (S44) | all defined | all defined | (ii) NH would lose toast slide, scrim fade, skeleton pulse, spinner turn → fix in GS first |
| Root ref / root class | none | `t-ref=root`; `.pbnh` scopes 600+ lines of step CSS and all `--pbnh-*` tokens | `t-ref=root`; `.pbws` scopes step CSS | (iii) prop `rootClass` (e.g. `'pbnh'`) so step styles and tokens keep working, + a way to reach the root (e.g. `onRoot`/`t-ref` forwarded) |
| Coach anchors | none | `data-coach="nh-rail"` on nav, `"nh-record"` on aside (pb_learn test S87) | none | (iii) props `railCoach`/`asideCoach` — the pb_learn test only accepts literal `data-coach="nh-rail"` or `coach="'nh-rail'"` text in `new_hire_studio.xml` |

---

## E. Risk facts

| # | Fact | Where |
|---|---|---|
| S116 | Tests that break if shell class names/DOM change: **none assert `pbnh-`/`pbws-`/`pbgs-` classes.** What does break: `pb_learn` `test_anchor_registry` `test_01`/`test_05` if `data-coach="nh-rail"` / `"nh-record"` leave `pb_new_hire/static/src/xml/new_hire_studio.xml` (S87); `pb_workforce_setup` `test_p5a.test_01` if `setup_studio.js` loses the 7 `key: "x", n: N` literals (S94); `pb_new_hire` `test_s5` / `pb_workforce_setup` `test_s4` if the registry lines move out of `new_hire_studio.js` / `setup_studio.js` (S91, S115); `pb_guided_studio` `test_23` if any new shell string contains leave/pay/employee/policy, `test_22` if a new shell `_t` msgid is missing from its `.pot` or an icon name is unknown (S3); `pb_workforce_setup` `test_p5a.test_04` if its `.po` gets an untranslated row; `pb_new_hire` `test_s6` if a `_t` string has no `.pot` entry (418 calls, floor 300). | as cited |
| S117 | JS (not tests) that breaks silently if NH shell methods move into the hook: pb_joining's prototype patches of `go`, `status`, `ask` (name signature), `later`, `ask_`, `toast(msg,{kind})`, `persist`, `nh.seen` (S79-S80). Selectors in NH code (S72) and `record_panel.js:24 closest(".pbnh-pv")`. pb_pay_builder's `pbnh-f-wage` id (S84). | as cited |
| S118 | Test method counts: NH 182 (13 files), WS 100 (10), pb_joining 84 (7), pb_pay_builder 48 (3, + JS unit test `static/tests/pay_format.test.js`), pb_pay_package 24 (4), GS 2 (1), LP 78 (10), pb_learn 422 (35). | `grep -c 'def test_'` |
| S119 | Where test commands/baselines are recorded: GS/LP/NH multi-worker command and per-module counts `docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md:219-242` (645 methods, 632 pass, 11 named baseline failures/errors, 2 skips); NH suite before/after `docs/handovers/newhire/NEWHIRE_P8_REPORT.md:192-201` (729→762, 1 shared pre-existing failure); NH/WS run recipe `docs/handovers/newhire/NEWHIRE_FACTS_CORE.md:486-492` (refs `WFSETUP_P2_REPORT.md:20-23`, `WFSETUP_P5A_REPORT.md:20-24`); pb_joining `docs/handovers/joining/JOINING_REPORT.md:16-26` (Add employee 178/178 then); WS `WFSETUP_P9_REPORT.md:48` (207 tests pb_clock+WS). Ledger traps: tests hang after "post-tests" with `--test-enable` (LP17/NH31); post_install tests run only for modules in `-u` (LP17). | as cited |
| S120 | Dependency graph: GS → web, pb_import_kit, pb_hub. LP → hr_holidays, **GS**, pb_timeoff, pb_ess_workforce, pb_filter_kit, pb_import_kit, pb_hub. NH → pb_pay_builder, pb_people_advanced, **pb_hub**, **pb_import_kit**, … pb_hiring, pb_updates (no GS, no WS; comment: "Workforce setup studio [is] feature-detected, never depended on"). WS → pb_workforce_workspace, pb_wf_kit, **pb_import_kit**, **pb_hub**, pb_timeoff, pb_attendance_policy. pb_joining → pb_pay_builder, NH, pb_hiring, pb_people_hub, pb_onboarding, pb_filter_kit, pb_import_kit, pb_hub. pb_pay_builder → pb_formula_studio, pb_hr_payroll_formula, pb_import_kit, pb_scheme_map, pb_pay. pb_pay_package → pb_formula_studio, pb_pay_builder, pb_contracts, pb_hiring. Adding GS to NH or WS creates no cycle and pulls in nothing new (GS's own deps are already deps of both). None of these has `auto_install: True`. | manifests: GS `:6`; LP `:34-48`; NH `:54-85`; WS `:54-61`; pb_joining `:8`; pb_pay_builder; pb_pay_package |
| S121 | Is GS installed on every live database? NOT VERIFIED (repo cannot tell). LEAVEPOLICY report: a parallel release (`CodexSingaporeOffer`, commit `80ddf3d27`) named `pb_guided_studio,pb_leave_setup,pb_timeoff,pb_new_hire` across payobook, payobook_template, p0clone, rize, sudima at 02:56 UTC 12-01; "Its outcome was unverified." Whether `-u pb_new_hire` installs a newly added, uninstalled dependency on its own: NOT VERIFIED. | `LEAVEPOLICY_REPORT.md:242-248` |
| S122 | Asset order: bundle order follows the dependency order (WS35, `WFSETUP_LEDGER.md:88`), so with a new `depends` GS's SCSS/XML load before NH/WS — a host rule of equal specificity written later wins (NH33 trap, S78). Both roots use `.pbim.<prefix>` (0,2,0). `@keyframes` are global names (no clash: prefixes differ). New asset files need manifest entry + version bump; asset attachments are cleared per DB on release (LP14). Sass `min()/max()` with mixed units breaks the whole bundle: write `unquote()` (WS11/LP13). | as cited |
| S123 | OWL traps on these screens: setting studio state from a step's `onWillStart` → endless reload loop (WS24, `WFSETUP_LEDGER.md:76`); focus from `requestAnimationFrame` can run before the patch (NH34 `NEWHIRE_LEDGER.md:182-183`, WS50 `:105`) — GS `select()` focuses `main h1` from rAF (S19); a new `markup()` per render flickers (LP12); `_t` import must be exactly `import { _t } from "@web/core/l10n/translation";` (WS40). | as cited |
| S124 | Churn, last 7 days (`git log --since='7 days ago'`): NH 45 commits, WS 12 (59 distinct, merges included). Per file: `new_hire_studio.xml` 20 (last `1d2eef3a8` 12-01 16:29), `new_hire_studio.js` 16 (last `80ddf3d27` 12-01 13:56), `step_pay.js` 9 (last `27099d9e8` 12-01 16:39), `record_panel.js` 9 (11-29), `step_check.js` 9 / `studio_util.js` 8 (11-28), `new_hire_studio.scss` 12 (last 11-26), `pb_new_hire.pot` 11 (11-29); WS: `setup_studio.js` 6 (last 11-25), `setup_studio.xml` 10 (11-25), `setup_studio.scss` 8 (11-25), `preview_panel.js` 4 (11-25); only `takeover.js` + `test_p5a.py` touched since (11-30 `3291a8198`). GS 6 commits, all 12-01. | git |
| S125 | Today's NH commits (offer/pay sessions: `dce8bbfd4` Indonesia 11:48, `80ddf3d27` Singapore 13:56, `1d2eef3a8` India CTC 16:29, `7e111b2df` 16:33, `27099d9e8` 16:39) touch `new_hire_studio.js` hunks at `:63, :79, :217-218, :469-487, :1052-1060, :1157-1165, :1512` (P2_KEYS, api, example/SG profile, pickTeam/patch, sendDraft) and `new_hire_studio.xml` `:521-600` (StepPay) — **none touch the chrome template `:8-152` or the shell JS `:1311-1500, 1654-1706`**, but they are in the same two files. HOT: `new_hire_studio.js`, `new_hire_studio.xml` (StepPay region), `step_pay.js`, `models/*_offer.py`, `payslip_example.py`. QUIET: `new_hire_studio.scss` (since 11-26), `step_check.js`/`studio_util.js` (11-28), all WS static files (11-25). Open worktrees with NH work today: `/private/tmp/india-pay-methods`, `/private/tmp/sg-offer-20261201`, `/private/tmp/rize-id-offer-20261201` — all clean (committed); no worktree has uncommitted changes in NH/WS/GS/pb_joining/pb_pay_builder (checked `git status` in those plus recruit2, joining, paybuilder and the main checkout). | git |
| S126 | A third old copy exists: Updates flow `pbu-fl-` (Standard §9) — out of scope here. | `GUIDED_STUDIO_STANDARD.md:194-195` |

### NOT VERIFIED (collected)
1. GS installed on all five live databases (S121).
2. Whether upgrading NH/WS after adding `pb_guided_studio` to `depends` installs it automatically where missing (S121).
3. Which catalogue (GS or NH/WS) supplies the vi/id text for a string rendered by the shared template at runtime (S93).
4. Theme modules overriding `--pbim-*` (only `pb_import_kit` read) (S31); Manrope availability not checked (standard says it is not loaded).
5. Whether OWL re-renders the shell's eyebrow/h1 when a step's `heading` is a host getter (step objects are not reactive) — relevant only if NH headings were moved into the shell.
6. No browser run: no pixel measurements of the three screens in this study.

---

## F. Recommendation (OPINION, not fact)

1. **Fix the shell first, in its own slice, proven on Leave policies**: add the four missing keyframes (S44); pass `beforeLeave` arguments through (S25); persistent toast slot with `{kind, action, ms}` and an icon (S23); `confirm()` that accepts ok/cancel labels and which button is the safe one; progress ARIA; optional props, all defaulting to today's LP behaviour: `rootClass`, `header` (off = step renders its own), `showSaved`, `skip {show, disabled, title}`, per-step `next`/`back` labels, `kbdHint`, `asideLabel`, rail/aside coach strings, and slots `back`, `top-extra`, `primary`, `skeleton`, `state`. Every new string must pass GS `test_23`.
2. **Add employee next, chrome only.** Root becomes `pbim pbgs pbnh` (via `rootClass`) so the ~600 lines of step CSS and every `--pbnh-*` token keep working untouched; delete only the shell rules from `new_hire_studio.scss` (S74). Keep the step headers in the step templates (`header:false`). Keep `HubBackChip` through the `back` slot. Keep NH's own `ask`, `later`, `ask_`, `toast`, `go`, `status`, `persist`, `seen` as prototype methods (thin wrappers where they delegate) — pb_joining patches them (S80). Keep `data-coach="nh-rail"/"nh-record"` text in `new_hire_studio.xml` (S87). Update the five DOM lookups (S72).
3. **Breakpoints are a decision, not a detail**: GS (1179/759, two side cards side by side, static top bar on phones) differs from NH/WS (1180/820/600). "No difference" means either GS adopts NH's breakpoints (changes Leave policies) or a modifier class keeps NH's. Same for the side-column height (LP30 fix would change NH by 46px — arguably a fix).
4. **Do not keep old shell class names as CSS aliases**; keep only the root prefix class. Aliases double the maintenance the move is meant to remove.
5. **Slice NH around the hot files**: land the shell slice on a fresh base after the offer sessions pause; the chrome template and shell JS regions were untouched by today's five commits, so a rebase should be mechanical, but the files are the same.
6. **Workforce setup: probably not worth it under a strict "no visible difference" rule.** It shares the least (232/320 grid, one rail heading, no skip/saved/keyboard/leave guard, server-side status, three kinds of primary button, stage-centred Undo toast, no step animation). Making the shell reproduce all of that adds many knobs for one screen. If the owner accepts small visible alignments (grid width, rail groups, keyboard shortcuts, step rise), it becomes a reasonable final slice; otherwise leave WS alone and note it as the documented exception.
