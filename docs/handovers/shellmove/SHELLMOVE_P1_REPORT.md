# SHELLMOVE P1 — report (shared shell hardening, proven on Leave policies)

Built from `SHELLMOVE_P1_HANDOVER.md` in worktree `gitlocal-worktrees/shellmove`. Ledger:
`SHELLMOVE_LEDGER.md` (rulings SM-R1–R7, gotchas SM1–SM9).

## Commits (on `19.1`, fast-forward, no history rewritten)

| Commit | What |
|---|---|
| `797e6f30d` | SHELLMOVE docs: facts study and P1 handover |
| `7c26cc906` | SHELLMOVE P1: shared shell can host the older studios (+ ledger) — **released commit** |
| this commit | this report |

Only `pb_guided_studio` changed (19.0.1.0.1 → 19.0.1.1.0). `pb_leave_setup` needed no host adjustment.
`pb_new_hire`, `pb_workforce_setup`, `pb_joining`, `pb_updates` untouched.

## Tests (local only, `~/odoo19`, fresh copies of `lf_base_20261201`)

Command: `-u pb_guided_studio,pb_timeoff,pb_leave_setup --test-enable --test-tags /pb_guided_studio,/pb_leave_setup`
(`pb_timeoff` must be upgraded too, SM1). Before = base commit modules via `git archive` (SM2).

| | Before (`797e6f30d`) | After (`7c26cc906`) |
|---|---|---|
| Methods run | 80 | 83 (+3 new shell tests) |
| Failed / errors | 2 / 0 | 2 / 0 |
| Shell (`pb_guided_studio`) | 2 pass | 5 pass (test_22, 23, new 24, 25, 26) |

The 2 failures are the known baselines, same names before and after: `TestPortalHttp.test_p4_the_page`,
`TestStarters.test_r2_nothing_on_install`. **No non-baseline failure.**

New tests: `test_24` (T1, every `animation` name has its `@keyframes`), `test_25` (T2, every P1 prop/slot/option/
member name and the D2/D3/D4 markers exist), `test_26` (T2, every `.pot` msgid is in vi_VN and id_ID with a
non-empty msgstr, same placeholders, no vendor word). T3 = the existing `test_23` (passes with the new string).

## Final API (as built; line numbers at `7c26cc906`)

JS = `pb_guided_studio/static/src/js/guided_studio.js`, XML = `…/xml/guided_studio.xml`, SCSS = `…/scss/guided_studio.scss`.

### `GuidedStudio` props (list at JS:184)

| Prop | Default | Effect | Where |
|---|---|---|---|
| `crumbs` | now optional (`[]`) | as before | XML:9 |
| `backLabel` | now optional | as before | XML:7 |
| `rootClass` | `""` | root = `pbim pbgs <rootClass>`; root has `t-ref="root"` | XML:4 |
| `header` | `true` | `false` = no `.pbgs-q` (eyebrow/h1/lead); step body draws its own | XML:37 |
| `showSaved` | `true` | `false` hides the Saved indicator | XML:13 |
| `skip` | `{}` | `{show, disabled, title}`; `show:false` hides; a given `disabled`/`title` replaces the built-in rule (hidden on last step; disabled while last step locked; no title) | JS:216-223, XML:15 |
| `kbdHint` | `false` | `span.pbgs-nav-k[aria-hidden] > span.pbgs-kbd "Ctrl" + "Enter"` (not translated) right before the primary, pushed beside it with `margin-left:auto`; hidden ≤759px; shown only when a primary is shown | XML:42, SCSS:136, :325 |
| `backTitles` | `false` | footer back button shows the previous step's `title` instead of "Back" | XML:41 |
| `groups` | `{required, optional, finish}` (fixed labels) | replaces the whole map `{groupKey: label}` for rail headings and eyebrow | JS:196-202 |
| `railLabel` | "Steps" (translated) | `nav` `aria-label` | JS:204, XML:23 |
| `asideLabel` | none | `aside` `aria-label` | XML:49 |
| `railCoach` / `asideCoach` | none | `data-coach` on `nav` / `aside` | XML:23, :49 |
| `asideClass` | `""` | extra classes on `aside.pbgs-side` | XML:49 |
| `state` | `false` | `true` = the `state` slot replaces the work area (rendered bare, no wrapper); top bar stays; `loading` wins over `state` | XML:20-21 |

### Step object (new optional fields)

| Field | Default | Effect | Where |
|---|---|---|---|
| `next` | none | footer primary label for this step (wins over "Save and continue"/"Next") | XML:45 |
| `n` | index + 1 | number in the rail dot AND in the eyebrow | JS:203, :207; XML:30 |
| `group` (existing) | — | unknown/missing → no rail heading, eyebrow "Step n of m" (new msgid) | JS:200-211 |

### Slots

| Slot | Default | Where |
|---|---|---|
| `back` | built-in `pbgs-btn--out` back button | XML:6-7 |
| `crumb` | built-in `div.pbgs-crumb` (whole div replaced) | XML:8-9 |
| `top-extra` | nothing; after Saved/progress/Skip, before the readonly action | XML:17 |
| `primary` | built-in primary (hidden on last step); the slot renders on every step incl. the last | XML:43-45 |
| `skeleton` | three 240px grey blocks; slot renders inside `div.pbgs-work[aria-busy=true]` (3-column grid) | XML:20 |
| `state` | — (see prop) | XML:21 |
| `default`, `footer-extra`, `facts`, `example`, `overlay` | unchanged | XML:38, 46, 49, 51 |

### Hook `useGuidedStudio(options)` — new options

| Option | Default | Effect | Where |
|---|---|---|---|
| `initialStep` | none | a key or a function returning one; wins when it names a known step | JS:18-29 |
| (D5) | — | otherwise `?step=` is used only when `router.current.action` equals this action's id / xml_id / path; else the first step | JS:25-28 |
| `markSeenOnEnter` | `false` | `true`: `go()` also marks the destination seen | JS:63 |
| `scroll` | `"instant"` | `"smooth"` scrolls the root smoothly, instant under reduced motion | JS:129 |
| `canGo(key)` | none | returning `false` locks the step (same as `locked(key)` true); `locked` unchanged | JS:54 |

### Studio object — new / changed members

| Member | Behaviour | Where |
|---|---|---|
| `rootEl` | the root element once `GuidedStudio` is mounted, else `null` (`_attach/_detach` are internal) | JS:48-50, 189-193 |
| `canGo(key)` | known step and not locked | JS:55 |
| `go(key, {focus})` | as before; `markSeenOnEnter`; after OWL has patched (effect + rAF): scroll root to top, then focus `#<focus>` (and `scrollIntoView` centre) if present, else `main h1` | JS:56-72, 122-139 |
| `select(key, {focus})` | sets step + `updateActionState({step})`, bumps `state.turn` so the effect runs | JS:68-72 |
| `toast(msg, {kind, action:{label, run}, ms})` | plain string works as before (no icon); `kind` ok/error/info adds class `is-<kind>` + icon `checkCircle`/`triangleAlert`/`info`; action button `.pbgs-toast-b`; `ms` default 7000; empty message shows nothing | JS:89-94; XML:52-54 |
| `closeToast()`, `toastAction()` | close; run the action then close | JS:95-103 |
| `confirm(title, line, label)` | unchanged: "Cancel" plain + label primary, Cancel focused | JS:104-117 |
| `confirm({title, line, ok, cancel, safe, scrimCancels})` | `safe:"ok"`→ [Cancel][ok primary, focused]; `safe:"cancel"` → [ok plain][cancel primary, focused]; no `safe` = legacy look; `cancel` default "Cancel"; `scrimCancels` true = click on the backdrop answers false | JS:107-117, 140-146; XML:55-66 |
| `state.toast` | now `null` or `{id, msg, kind, action}` (was a string) | JS:37, 92 |
| Live region | `div.pbgs-toast-slot[role=status][aria-live=polite]` always mounted | XML:52 |

### Defect fixes

| # | Fix | Where |
|---|---|---|
| D1 | `@keyframes pbgs-fade/turn/pulse/toast-in` (Add employee curves); `.pbgs-skeleton` pulses | SCSS:339-343, :313 |
| D2 | `beforeLeave: (...args) => options.beforeLeave?.(...args) ?? true` | JS:147 |
| D3 | keydown ignored when the target is outside the root (body/html still count, SM-R5) or the shell is not mounted | JS:153-156 |
| D4 | `role=progressbar` + `aria-valuemin/max/now/valuetext`; dialog `aria-labelledby="pbgs-dlg-t"`; crumb "›" in `span[aria-hidden]` | XML:14, 55-56, 9 |
| D5 | URL step only for this action; `initialStep` | JS:18-29 |
| D6 | no empty rail `h3`; eyebrow "Step n of m" (new msgid; vi "Bước %(n)s/%(m)s", id "Langkah %(n)s dari %(m)s") | JS:200-211; i18n |

## Deviations and choices (and why)

1. **Plain-string toast has no icon** (SM-R3). The handover says "icon by kind"; giving an untyped toast the "ok" icon
   would change every Leave policies toast. P2: Add employee's wrapper must pass `kind` (its default was `"ok"`).
2. **Body counts as inside for keys** (SM-R5): strict D3 would stop Ctrl+Enter / Alt+↓↑ on a freshly opened Leave
   policies screen where nothing is focused. Other screens' dialogs are still excluded (proved: focus on a control
   outside the shell + Ctrl+Enter → the studio no longer moves; old code moved a step).
3. **`canGo`** added as an option and a member (SM-R6) — the handover line was ambiguous; `locked` keeps its meaning.
4. **`safe` ordering**: the primary button is always on the right (SM-R4); legacy call unchanged.
5. **Skeleton pulse** added on the existing grey blocks (SM-R7) so "skeleton pulses" holds on Leave policies.
6. **Eyebrow uses `step.n`** when given (consistent with the dot). Leave policies passes no `n`.
7. **`aria-valuetext`** = the progress words, added beside the required progressbar attributes (no pixels).
8. **Heading focus after load** now works (SM4): the first `select()` after a host load really focuses the `h1`
   (old code's bare rAF ran before the patch). No outline on `h1:focus`, so no visible change.
9. Kbd labels "Ctrl"/"Enter" are `t-translation="off"` (key names), so no new msgid for them.

## Verified by running vs not

Ran (local copies only, headless browser over CDP, SM3):
- Old code vs new code, same data, same script, geometry of every shell element (≈50 boxes each: position, size,
  colour, background, font size, text) at **1440 / 1180 / 820 / 390** on step 1: **identical** at all four widths.
- Full walk on both servers: list → Add a policy → rail locked before step 1 (7 steps disabled) → Ctrl+Enter on an
  empty form does nothing → fill + Ctrl+Enter from a field saves and moves to step 2 (Saved shown) → Alt+↓ / Alt+↑ →
  Skip to the end → Back → rail jumps → Publish a DEMO policy ("DEMO Shellmove check … is live") → Open the policy
  (read-only) → Set end date → toast → Change from a date → new draft on step 2 → bad number + Back → "Leave without
  saving?" dialog (Tab cycles Cancel ↔ Leave screen, Esc closes) → Delete this draft → back on the list.
  Geometry snapshots at 7 states (new, yearly, check, kinds, live, live+toast, draft) **identical**; toast box and
  dialog box/buttons identical; console errors **0** on both. Differences found = only the intended ones: progressbar
  ARIA, crumb `aria-hidden`, dialog `aria-labelledby`, keyframes now defined (toast `pbgs-toast-in`, scrim
  `pbgs-fade`, skeleton `pbgs-pulse`, spinner `pbgs-turn` resolve), toast inside the persistent live region, D3,
  heading focus after load (SM4).
- Every new prop/slot/option exercised on a throw-away client action registered from the console (no file change):
  rootClass, header false (own h1 focused after go), showSaved false, skip {disabled,title}, top-extra, kbdHint
  placement, backTitles, groups, unknown-group eyebrow "Step 3 of 3", n in dot/eyebrow, railLabel/Coach,
  asideLabel/Coach/Class, initialStep (function), markSeenOnEnter, go(key,{focus}), toast plain / kind+action / ms,
  confirm safe:cancel + scrimCancels, legacy confirm (scrim does not close), safe:ok, skeleton slot, state slot,
  back/crumb/primary slots, canGo option, rootEl. All as specified, 0 console errors.
- vi_VN / id_ID: the served catalogue carries "Step %(n)s of %(m)s" and "Steps" in both languages.

Not run: the reduced-motion switch in a browser (rule unchanged); a real keyboard in a headed browser (keys were sent
as CDP key events); D5 with a foreign action's `?step=` in the URL (read, not exercised — Leave policies selects
its own step after loading anyway); the live browser check (architect's job).

Pre-existing, unchanged (SM5): Leave policies' own "Change from a date" dialog focuses its date field only on the
first opening per page — identical on old and new code.

## Release

`/opt/deploy-notes.md`: no open START. From the worktree at HEAD `7c26cc906` (= origin/19.1):
`WHO="Opus SHELLMOVE P1" tools/release.sh normal pb_guided_studio` →
**RESULT: OK** (unit `pbrel-20261201-143756-42936`, nightly backups 19 h old, 5 upgrades EXIT=0 errors=0, crons
unchanged, ~2 min total). Installed `pb_guided_studio` 19.0.1.1.0 on payobook, payobook_template, p0clone, rize,
sudima. Server module tree hash = commit tree hash (`79c9f6c0…`). No ERROR/CRITICAL/Traceback in the server log after
the start. payobook.com, rize, sudima, p0clone answer 200 (template: internal 200, public 404 as always).
Nothing changed by hand anywhere; no test ran on the server.

## For P2 (traps)

- SM7: `railCoach="'nh-rail'"` does not satisfy pb_learn's anchor test (case-sensitive `coach="'key'"`); extend the
  test or keep a literal `data-coach="nh-rail"` in `new_hire_studio.xml`. Same for `nh-record` / `asideCoach`.
- SM8: `header:false` still wraps the body in the shell's keyed `.pbgs-step-in` (rise); NH steps have their own.
- SM9: `state` slot is bare; `skeleton` slot sits in the 3-column grid; `loading` wins over `state`.
- SM6: `state.toast` is an object now.
- NH's toast default kind was `"ok"`: pass `kind` explicitly or icons disappear.
- NH's `confirm` order was [Leave][Stay here primary]: use `confirm({…, ok:"Leave", cancel:"Stay here", safe:"cancel",
  scrimCancels:true})`. The words "Leave"/"Stay here" stay in NH (shell test_23 forbids "leave").
- NH ignored keys with nothing focused; the shell accepts them (SM-R5). NH's Enter-to-next-field stays in NH.
- The shell's eyebrow uses Title-case group labels; NH writes its own eyebrows (header:false).
- `go()` returns early for the current step even with `{focus}` (unchanged rule) — a "Change" link to a field on the
  same step needs host focus.
- `pb_joining` patches NH prototype methods (`go`, `toast(msg,{kind})`, `ask_`, `status`, `seen`): keep thin wrappers.
- Local test DBs: SM1/SM2; browser recipe: SM3.
- Local scratch databases left behind (safe to drop): `sm_before`, `sm_after`, `sm_ui`, `sm_ui_before`.
