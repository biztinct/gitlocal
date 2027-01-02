# SHELLMOVE P2 — report (Add employee renders through the shared shell)

Built from `SHELLMOVE_P2_HANDOVER.md` in worktree `gitlocal-worktrees/shellmove`. Ledger: `SHELLMOVE_LEDGER.md`
(new rulings SM-R8–R15, gotchas SM10–SM17).

## Commits (on `19.1`, fast-forward, no history rewritten)

| Commit | What |
|---|---|
| `df5bc8f9a` | SHELLMOVE P2 shell: optional knobs Add employee needs to look unchanged (`pb_guided_studio` 19.0.1.2.0) |
| `d95950705` | SHELLMOVE P2: Add employee renders through the shared shell (`pb_new_hire` 19.0.1.10.0, `pb_learn` anchor test, ledger) — **released commit** |
| this commit | this report |

## Tests (local only, `~/odoo19`, fresh copies of `lf_base_20261201`)

One run per side: `-u pb_guided_studio,pb_timeoff,pb_leave_setup,pb_new_hire,pb_joining,pb_pay_builder,pb_pay_package,pb_learn`
`--test-tags /pb_new_hire,/pb_joining,/pb_pay_builder,/pb_pay_package,/pb_guided_studio,/pb_leave_setup,/pb_learn:TestAnchorRegistry`.
Before = `git archive` of the base commit's `pb_new_hire`, `pb_guided_studio`, `pb_learn` + links to every other module (SM2);
after = a copy of the exact tree that was committed.

| Module (odoo.tests.stats count) | Before | After |
|---|---|---|
| pb_new_hire | 238 | 238 |
| pb_joining | 110 | 110 |
| pb_pay_builder | 54 | 54 |
| pb_pay_package | 32 | 32 |
| pb_guided_studio | 7 | 7 (test_25 now also names the P2 knobs) |
| pb_leave_setup | 100 | 100 |
| pb_learn TestAnchorRegistry | 12 | 12 (test_01 passes with `railCoach` / `asideCoach`) |
| **Total** | 431 — 4 failed, 2 errors | 431 — 4 failed, 2 errors |

The same six names on both sides, all baseline, **no non-baseline failure**:
- `pb_learn` `test_05_no_stray_anchors` — stray anchors in pay-run / payslip / contract / delivery / reports / inbox templates (not Add employee).
- `pb_leave_setup` `TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install` (known since P1).
- `pb_new_hire` `test_s6` — `step_pay.js` "Could not split this target. Check the amount and try again." has no catalogue entry
  (another session's pay-step string; left alone: step content is a non-goal).
- `pb_joining` `test_t63…`, `test_t50…` — the local machine cannot make PDFs.

## Before/after comparison (the acceptance test)

Two local servers on the same database copy (old code / new code), headless browser, 33 states per width at **1440 and
1280**: the 7 steps empty, the 7 steps filled, three toasts (ok / error / with action) and close, the leave dialog
(Esc, click outside, Stay here), the loading skeleton, "your unsent hire was kept", no-access card, load-error card,
add-a-team card, the done card after Send, a step after Send. Per element: position, size, colour, background,
font, borders, radius, padding, shadow, opacity, text, title, aria-label, disabled, focus. **1,249 elements compared
per width.** Console errors: 0 on both.

| Difference found | Mapped / fixed |
|---|---|
| Warn dots show the triangle, not the number | A3 |
| Record card: no longer sticky or self-scrolling; the side column is (766 px visible at 900 px high, 76 px room); page 76 px taller at the bottom | A2 |
| Progress number 2 px narrower (not tabular) | **fixed** — shell `progressClass` |
| Dialog buttons spread to both sides | **fixed** — `confirm({align: "end"})` |
| Keyboard-focused shell buttons got a 6 px corner | **fixed** — host focus ring skips `pbgs-` controls (SM10) |
| Crumb separator colour / spacing | **fixed** — `crumb` slot with the shell's classes (SM11) |
| Toast close cross 16 px, no tooltip | **fixed** — `toastClose` |
| After the dialog closes, focus returns to what had it before (was: nowhere) | not visible; kept as part of "the shell owns the dialog" (SM-R14) |

Behaviour walk (both servers, same script): first field focused on arrival; Enter moves field to field and runs the
step button on the last box; Ctrl+Enter from a field moves on, with nothing focused does nothing (kept, SM-R15); rail
"Team defaults are ready" turns green on arrival; clicking the current step; Skip disabled then enabled; "Change" on
the pay row focuses `#pbnh-f-wage`; leave dialog (Esc, Stay here, Leave); reload keeps the hire with "Start again";
`?step=pay` deep link — **identical** except Alt+↓/↑ (A6) and the dialog focus return.

`pb_joining` walk (both servers): "Keep your unsent hire?" (Keep focused), bring a joining across (rail lines "From
Hiring / From the signed offer / Team defaults / From DEMO, checked by you", six steps seen, lands on the first warn
step), error toast with icon, the offer door (lands on step 5 with the papers editor open) — **identical**.

Widths: 1180 / 1024 / 820 / 390 — no sideways scroll, side card present and full width of the side area. 1024
identical to before; 1180, 820, 390 follow the shell's breakpoints (A1). Vietnamese and Indonesian checked once each:
shell words from the shell catalogue (A5: "Chuyển đến bước cuối" / "Ke langkah terakhir", "TÙY CHỌN, CÓ GIÁ TRỊ MẶC
ĐỊNH" / "OPSIONAL, DENGAN NILAI AWAL"), Add employee's own words unchanged.

Leave policies (shell touched): the P1 scripts re-run on both servers — 4 widths + 55 walk checks **identical**.

## Lines removed

`new_hire_studio.js` −103 / +99 (docstrings and the shell glue added), `new_hire_studio.xml` −126 / +75,
`new_hire_studio.scss` −110 / +20. Catalogues: 8 msgids removed from `.pot`, `vi_VN.po`, `id_ID.po` (Ctrl, Enter,
Finish, Optional with defaults, Required, Skip to the end, Steps, the progress line).

## Shell additions (all optional; Leave policies unchanged)

`progressClass`, `footer` (false hides Back/Next), `toastClose {size, title}`, `confirm({align: "end"})`, option
`capture`, option `onSelect(key, from)` (also called when the current step is chosen again), modifier
`.pbgs-side--one`. See SM12.

## Deviations and why

1. **Crumbs through the `crumb` slot**, not the `crumbs` prop: the prop draws a differently coloured, differently spaced
   separator. Same words, still Add employee's catalogue.
2. **Shell `go()` and `onSelect`**: rail / Back / Skip / keys call the shell directly, so the "seen on arrival" rule and
   the stored draft live in `onSelect`; `go(key, field)` still does bookkeeping and focuses a field on the current step itself.
3. **`readonly` while there is no data** (no-access / load-error cards) hides progress and Skip in the top bar, as before.
4. **Keys in the capture phase** (`capture: true`): Add employee always took Ctrl+Enter before the step's controls
   (scheme tiles and the advance switch answer Enter themselves).
5. **Focus ring rule scoped** with `:where(:not([class*="pbgs-"]))` instead of deleting the duplicated base rules (SM10).
6. Small, not visible: a held-down Ctrl+Enter no longer repeats; a toast with an empty message now shows nothing; the
   shell's dialog traps Tab and returns focus (SM-R14).
7. `pb_learn` released with the other two because its anchor test changed (test file only, version unchanged).

## Verified by running vs not

Ran: everything above, locally. Not run: a real keyboard in a headed browser (CDP key events); reduced-motion in a
browser; Ctrl+Enter on a scheme tile / advance switch (needs a country with several schemes; reasoned from the
capture-phase order); the live browser check (architect's job).

## Release

`/opt/deploy-notes.md`: no open START. From the worktree at HEAD `d95950705` (= origin/19.1):
`WHO="Opus SHELLMOVE P2" tools/release.sh risky pb_new_hire,pb_guided_studio,pb_learn` → **RESULT: OK**
(21:32–21:39 UTC, nightly backups, 5 upgrades EXIT=0 errors=0, crons unchanged on all five, ~7 min).
Installed on payobook, payobook_template, p0clone, rize, sudima: `pb_new_hire` 19.0.1.10.0, `pb_guided_studio`
19.0.1.2.0, `pb_learn` 19.0.20.12.1 (= manifests). Server module trees hash-identical to the commit for all three.
0 ERROR / CRITICAL / Traceback in the server log after the start. payobook.com, rize, sudima, p0clone answer 200
(template: internal 200, public 404 as always). Nothing changed by hand anywhere; no test ran on the server.

## For P3 (Workforce setup, allowed to adopt the standard look)

- The host stylesheet loads after the shell's: a host root rule of equal weight beats shell classes (SM10). Copy the
  `:where(:not([class*="pbgs-"]))` focus-ring guard; do not delete host base rules blindly.
- Put move bookkeeping in `onSelect`, not in a host `go` (SM13); track `studio.state.turn` in host focus effects (SM14).
- One side card → `asideClass="'pbgs-side--one'"`; give the card `flex: none` (SM15).
- Workforce setup's 232/320 grid, single rail heading, stage-centred Undo toast and three primary shapes are exactly the
  differences the owner allowed to align; `groups`, `primary` slot, `top-extra` slot and `toastClose` cover most of it.
- `test_p5a.test_01` there needs the literal `key: "x", n: N` step entries (S94) — keep them when adding `group`.
- Local scratch databases left: `sm2_before`, `sm2_after`, `sm2_ui_b`, `sm2_ui_a` (safe to drop).
