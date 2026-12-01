# SHELLMOVE — ledger (rulings and gotchas)

Every SHELLMOVE handover references this file. Append; never rewrite history. IDs are stable.
The LEAVEPOLICY ledger (`docs/handovers/leavepolicy/LEAVEPOLICY_LEDGER.md`, LP1–LP32) also binds.

## 1. Rulings

| ID | Ruling | Source |
|---|---|---|
| SM-R1 | Every shell addition is optional and defaults to today's behaviour; Leave policies must look and behave exactly as before except the P1 defect fixes D1–D6. | P1 handover §1 |
| SM-R2 | The standard's breakpoints, side-column height and warn-dot icon stay; Add employee adopts them in P2. | architect, P1 handover §1 |
| SM-R3 | A plain-string `toast(msg)` keeps the old look: no icon. The kind icon (`checkCircle` / `triangleAlert` / `info`) appears only when the caller passes `kind`. | P1 build: chosen so Leave policies stays unchanged |
| SM-R4 | `confirm()` without `safe` keeps the old dialog: "Cancel" (plain, focused) then the ok label (primary). With `safe`, that button is the primary and takes focus. The primary button is always the right-hand one, so `safe:"cancel"` gives [ok plain][cancel primary] (Add employee's order). | P1 build |
| SM-R5 | D3 keyboard containment: keys whose target is outside the shell root are ignored, except when nothing is focused (target = body/html), so Ctrl+Enter and Alt+↓/↑ still work on a freshly opened Leave policies screen. | P1 build: Add employee ignores body too; harmless difference |
| SM-R6 | `canGo` exists both as an option (`canGo(key) === false` locks the step, same effect as `locked(key)` true) and as a studio member (`canGo(key)` = known step and not locked). `locked` keeps its exact meaning. | P1 handover wording "canGo(key) unchanged semantics of locked" |
| SM-R7 | The `skeleton` pulse is applied to the existing 240px `.pbgs-skeleton` blocks (Leave policies' loading state) as part of D1; no other new animation. | P1 handover §3 "skeleton pulses" |

## 2. Gotchas

| ID | Gotcha | Source |
|---|---|---|
| SM1 | The local test DB `lf_base_20261201` predates `pb_timeoff` 19.0.1.16.0: run with `-u pb_guided_studio,pb_timeoff,pb_leave_setup` (tags `/pb_guided_studio,/pb_leave_setup`), or every studio test errors on the missing column `notice_from_days`. | P1 baseline run |
| SM2 | Baseline from another checkout without touching the worktree: `git archive HEAD:<module>` for `pb_guided_studio`, `pb_leave_setup` AND `pb_import_kit` (the static test reads the sibling kit) into a folder placed before the worktree in `--addons-path` (first entry wins). | P1 |
| SM3 | The web client page sends `X-Frame-Options: DENY`, so width checks cannot use iframes; the Chrome extension window cannot be resized (full screen); the DevTools MCP profile may be held by another session. What works: a private headless shell (`~/Library/Caches/ms-playwright/chromium_headless_shell-1148/chrome-mac/headless_shell --remote-debugging-port=… --user-data-dir=<scratch>`) driven over CDP from Node 24 (global `WebSocket`), with `Emulation.setDeviceMetricsOverride` per width and `Network.setCookie` for a session created by `odoo-bin shell` (no password). | P1 walk |
| SM4 | Focus after a step change now runs from a `useEffect` (after OWL patched) + rAF, keyed on a `state.turn` counter that `select()` bumps. Side effect: the first `select()` after a host's load now really focuses the stage `h1` (before, the bare rAF ran before the patch and the focus was lost). `h1:focus` has no outline, so no pixel changes. | P1 walk (I:new before=body, after=H1) |
| SM5 | Leave policies' own "Change from a date" dialog focuses its date field from a bare rAF: it works on the first opening only, and on every later opening in the same page focus stays on body — identically on the old and new shell code (host quirk, not a shell change; not fixed in P1). | P1 walk, both servers |
| SM6 | `studio.state.toast` is now `null` or `{id, msg, kind, action}` (was a string). A host that read it would break; no host reads it today. | P1 |
| SM7 | `railCoach="'nh-rail'"` written in `new_hire_studio.xml` does NOT satisfy `pb_learn/tests/test_anchor_registry.py` `emits()`: it looks for the case-sensitive substring `coach="'nh-rail'"`, and the prop spelling gives `Coach="'nh-rail'"`. P2 must extend that test (accept `Coach="'key'"`) or keep a literal `data-coach="nh-rail"` in that file. | P1 reading of the test (`test_anchor_registry.py:124-135`, the check is at :133) |
| SM8 | With `header:false` the shell still wraps the step body in its keyed `div.pbgs-step-in` (rise animation). Add employee's step templates render their own `div.pbnh-step-in` (own rise): moving them under the shell nests two rising wrappers unless P2 drops one. | P1 |
| SM9 | `state` slot is rendered bare (no wrapper): the host supplies its own `div.pbgs-work.pbgs-work--one > section.pbgs-card.pbgs-fail`. `loading` wins over `state`. The `skeleton` slot renders INSIDE `div.pbgs-work[aria-busy=true]` (a 3-column grid), so give it three children. | P1 |
