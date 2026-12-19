# SHELLMOVE P1 — make the shared shell able to host Add employee (proven on Leave policies)

Owner ruling 2026-12-01: "start moving Add employee and Workforce setup onto the shared building blocks."
Programme: P1 shell hardening (this file) → P2 Add employee chrome onto the shell → P3 Workforce setup (awaiting an
owner decision; not in scope here).

Read first, in order: `SHELLMOVE_FACTS.md` (facts S1–S126, verified at `27099d9e8`; do not re-derive, re-check line
numbers after a rebase), `docs/design/GUIDED_STUDIO_STANDARD.md`, `docs/handovers/leavepolicy/LEAVEPOLICY_LEDGER.md`
(gotchas LP1–LP32 bind). Work only in `/Users/adity/Documents/GitHub/gitlocal-worktrees/shellmove` (branch
`shellmove`). Other sessions push to `19.1` all day: fetch + rebase before each commit.

Resolved since the facts were written: `pb_guided_studio` IS installed on all five live databases at 19.0.1.0.1
(architect checked the server 2026-12-01).

Standing rules: "Odoo" never in a user-visible string; English + vi_VN + id_ID for every new string (LP15); no new
shell string may contain leave / pay / employee / policy (shell test_23, S3); Lucide icons via `gsIcon`, no emoji;
no credentials in the repo; never `abm`; nothing changed by hand on rize or sudima.

## 1. Scope

Only `pb_guided_studio` changes (plus `pb_leave_setup` ONLY where a shell fix needs a one-line host adjustment —
list each in the report). **Every addition is optional and defaults to today's behaviour: Leave policies must look
and behave exactly as it does now, except the defects fixed in 1.1.** Do not touch `pb_new_hire`,
`pb_workforce_setup`, `pb_joining`, `pb_updates`.

### 1.1 Defects (fix)
- D1 (S44) define the four missing keyframes `pbgs-fade`, `pbgs-turn`, `pbgs-pulse`, `pbgs-toast-in`; take the
  curves from Add employee's `pbnh-fade/turn/pulse/toast-in` (`pb_new_hire/static/src/scss/new_hire_studio.scss:778-787`).
- D2 (S25) the leave guard passes its arguments through: `options.beforeLeave?.(...args)`.
- D3 (S26) the keydown handler ignores events whose target is outside the shell root (dialogs of other screens).
- D4 progress bar gets `role="progressbar"` + `aria-valuemin/max/now`; the dialog gets `aria-labelledby`; crumb
  separators move out of the read-aloud text (`aria-hidden` span), same pixels.
- D5 (S15) the initial step is read from the URL only when the route's action is this action; add option
  `initialStep` (a key or a function) that wins when given.
- D6 (S27) an unknown / missing `group` renders no rail heading and an eyebrow without the trailing "· ".

### 1.2 Additions (all optional; names are binding so P2 can be written against them)

Component `GuidedStudio` props:
| Prop | Default | Effect |
|---|---|---|
| `rootClass` | `""` | extra classes on the root (`pbim pbgs <rootClass>`) |
| `header` | `true` | `false` = the shell draws no eyebrow/h1/lead; the step body draws its own |
| `showSaved` | `true` | `false` hides the Saved indicator |
| `skip` | `{}` | `{show (true), disabled, title}`; when given, `disabled`/`title` replace the built-in rule |
| `kbdHint` | `false` | shows the `Ctrl` `Enter` hint beside the primary (classes `.pbgs-nav-k/.pbgs-kbd` exist, S38) |
| `backTitles` | `false` | footer back button shows the previous step's title instead of "Back" |
| `groups` | fixed three | map `{groupKey: label}` for rail headings and eyebrow |
| `railLabel`, `asideLabel` | "Steps", none | `aria-label`s |
| `railCoach`, `asideCoach` | none | `data-coach` attribute values on the rail and the aside |
| `asideClass` | `""` | extra classes on the aside |
| `state` | `false` | when true the `state` slot replaces the three-column work area (error / no access / empty), top bar stays |

Step object, new optional fields: `next` (primary button label for this step, e.g. "Next: role and place"),
`n` (number shown in the dot; default index + 1).

Slots (new): `back` (replaces the built-in back button), `crumb` (replaces the crumb), `top-extra` (right side of
the top bar, before the readonly action), `primary` (replaces the footer primary button), `skeleton` (replaces the
three grey blocks while `loading`), `state` (see prop). Existing slots unchanged.

Hook `useGuidedStudio` options (new): `initialStep` (D5); `markSeenOnEnter` (false; true also marks the destination
step seen); `scroll` (`"instant"` default | `"smooth"`, smooth is skipped under reduced motion); `canGo(key)`
unchanged semantics of `locked`. Studio object (new members): `rootEl` (the root element once mounted, else null);
`go(key, {focus})` — after the move focus `#<focus>` if present, else the stage `h1`; do the focus after OWL has
patched (S123: rAF alone can run early — use the same pattern Add employee uses, `new_hire_studio.js:237-246,
1430-1449`); `toast(message, {kind: "ok"|"error"|"info", action: {label, run}, ms})` — plain-string call keeps
working; a persistent `div.pbgs-toast-slot[role=status][aria-live=polite]` is always mounted, icon by kind
(`checkCircle` / `triangleAlert` / `info`), action button `.pbgs-toast-b`; `confirm(title, line, label)` keeps
working AND accepts one object `{title, line, ok, cancel, safe: "ok"|"cancel", scrimCancels}` — `safe` decides which
button is primary and focused; default labels stay "Cancel" + `label`.

Not in P1: no change to the standard's breakpoints, side-column height or warn-dot icon (architect ruling: the
standard's values stay; Add employee adopts them in P2).

## 2. Tests (extend `pb_guided_studio/tests/test_static.py`; keep the two existing methods green)
- T1 every animation name used in `guided_studio.scss` has a `@keyframes` of that name.
- T2 every new prop / slot / option name above appears in the JS/XML (static grep) and every new `_t` msgid is in
  the `.pot` and both `.po` files with a msgstr.
- T3 no banned word (test_23) in any new string.
- T4 `pb_leave_setup` full suite: only its 2 known baseline failures (see `LEAVEFIX_REPORT.md`).
Local only (LP17). Commands and baselines: `LEAVEPOLICY_REPORT.md` and `LEAVEFIX_REPORT.md`.

## 3. Local browser proof (console open, a local copy; never rize/sudima)
Leave policies as administrator: list → Add a policy → all 8 steps → publish a DEMO policy → Change from a date →
delete a draft. Check specifically: spinner turns, toast slides in, dialog backdrop fades, skeleton pulses; Saved
indicator, Skip to the end, rail lock before step 1, Alt+↓/↑ and Ctrl+Enter, leave-without-saving dialog, 1440 /
1180 / 820 / 390 widths — all as before. Any pixel difference other than D1/D4 is a failure.

## 4. Versions, commit, release
`pb_guided_studio` 19.0.1.0.1 → 19.0.1.1.0. One commit "SHELLMOVE P1: shared shell can host the older studios"
(+ the docs commit for the facts and this handover, + ledger entries appended to
`docs/handovers/shellmove/SHELLMOVE_LEDGER.md`, which you create: rulings and every new gotcha). Merge `shellmove`
into `19.1` without rewriting history, push. Check `/opt/deploy-notes.md` on the server (ssh alias `Payobook19v2`):
a START without DONE → wait up to 20 minutes, then stop and report. Then, from a checkout whose HEAD is the merged
commit:

    WHO="Opus SHELLMOVE P1" tools/release.sh normal pb_guided_studio

(add `pb_leave_setup` to both lists only if you changed it). Not `OK` → stop and report; do not improvise. Verify:
module tree byte-identical to the commit; installed version = manifest on payobook, payobook_template, p0clone,
rize, sudima; no new ERROR/Traceback after the start; sites answer 200. Never type or store a password; the
architect does the live browser check.

## 5. Report back (final message + `docs/handovers/shellmove/SHELLMOVE_P1_REPORT.md`, committed)
Commits; tests before/after with any non-baseline failure named; the final API exactly as built (a table P2 can be
written from: prop/slot/option, default, where implemented file:line); every deviation and why; what you verified by
running versus not; release result line; anything P2 should know (traps found).
