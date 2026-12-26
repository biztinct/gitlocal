# SHELLMOVE P3 — report (Workforce setup renders through the shared shell, adopts the standard)

Built from `SHELLMOVE_P3_HANDOVER.md` in worktree `gitlocal-worktrees/shellmove`. Ledger: `SHELLMOVE_LEDGER.md`
(new rulings SM-R16–R24, gotchas SM18–SM24).

## Commits (on `19.1`, fast-forward, no history rewritten)

| Commit | What |
|---|---|
| `6d9f48215` | SHELLMOVE: current step keeps its indigo number (`pb_guided_studio` 19.0.1.2.1, §0) |
| `f6809d6c4` | SHELLMOVE P3: Workforce setup renders through the shared shell (`pb_workforce_setup` 19.0.1.9.0, `pb_guided_studio` 19.0.1.3.0, ledger, standard §9) — **released commit** |
| this commit | this report |

## Tests (local only, `~/odoo19`, fresh copies of `lf_base_20261201`)

One run per side: `-u pb_guided_studio,pb_timeoff,pb_leave_setup,pb_new_hire,pb_workforce_setup,pb_workforce_workspace`
`--test-tags /pb_guided_studio,/pb_leave_setup,/pb_new_hire,/pb_workforce_setup,/pb_workforce_workspace`.
Before = `git archive` of `894c99eb3` for `pb_guided_studio` + `pb_workforce_setup`, links to every other module (SM2);
after = `git archive` of the committed tree `f6809d6c4`. `pb_clock` / `pb_workforce_workspace` / `pb_settings` tests
were searched: none exercises Workforce setup (`pb_workforce_workspace` was run anyway).

| Module (odoo.tests.stats count) | Before | After |
|---|---|---|
| pb_guided_studio | 7 | 8 (new `test_27`; `test_25` also names `arrowsMove`, `--pbgs-toast-bottom`, `action.icon`) |
| pb_leave_setup | 100 | 100 |
| pb_new_hire | 238 | 238 |
| pb_workforce_setup | 122 (the handover's "100" is out of date) | 122 |
| pb_workforce_workspace | 24 | 24 |
| **Total** | 383 — 3 failed, 0 errors | 384 — 3 failed, 0 errors |

The same three names on both sides, all baseline, **no non-baseline failure**:
- `pb_leave_setup` `TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install` (known since P1).
- `pb_new_hire` `test_s6_every_screen_sentence_is_in_the_template` (another session's pay-step sentence, known since P2).

## 4a. Before/after comparison (old code vs new code, same database copy, headless browser)

24 states per width at **1440 and 1280**: landing, the 7 steps, step 3 with the bulk bar, toast over the bulk bar,
toasts ok / error / with Undo and closed, the "..." menu open and closed with Esc, loading skeleton, load-error card,
restored. Per element: position, size, colour, background, font, borders, radius, padding, shadow, opacity, position
mode, display, gap, margins, text, title, aria-label, disabled, focus — chrome elements by name plus **every element
of the step body and of the person card** (5,459 elements compared per width). Console errors: 0 on both.

Two after-runs: as built, and with W1 neutralised in the browser (grid forced back to 232 / 320, top gap 14, bar
120 px). With W1 neutralised the **only** differences left are the rail (W2, W8, §0), the Ctrl Enter hint (W4),
the side column (W6), the toast (W7) and the heading taking focus after a step change (W3) — no step-content
element differs in any style, size or position.

| # | Difference (measured at 1440; 1280 the same) | Before → after |
|---|---|---|
| W1 | grid columns | rail 232 → 236, centre 748 → 736, side card 320 → 328 (x 1100 → 1092); step body x +4 px, widths −12 px where fluid (303 of 735 body elements unchanged in width) |
| W1 | top bar | gap 14 → 12; progress bar 120 → 110 px (block 241 → 231 wide); crumb, back chip and "..." button unchanged |
| W2 | rail headings | "SET UP IN THIS ORDER" (1 heading) → REQUIRED / OPTIONAL, WITH DEFAULTS / FINISH (3); rail 432.5 → 499.5 tall; heading padding-bottom 8 → 6, line-height 13.2 → 15.4 px; steps 5–7 move down 33.5 / 33.5 / 67 px |
| §0 | current dot | always its number on indigo (was: green tick when done, number on amber when needing attention) |
| W8 | warn dot, not current | number on amber → amber triangle |
| W3 | step change | step body rises (shell `pbgs-rise`); the step's question takes focus (`h1`, no ring; computed radius 6 px, invisible); scroll stays smooth; landing after load unchanged (no focus, no scroll) |
| W4 | footer | "Ctrl Enter" hint beside the solid button on steps 1–6 (none on step 7, which has no solid button) |
| W6 | side column | the card sits in the shell's `aside` (sticky + own scroll, 76 px room below); the aria-label "See it on a real person" moves from the card to the column; skeleton side column likewise |
| W7 | toast | 14 px to the right (viewport centre, was centre of the working area) and 64 px lower (28 px from the bottom, was 92) when there is no bulk bar; with the bulk bar it keeps 92 px (y 758 both); same size, colours, icon, Undo with its icon, 14 px close cross with "Close" |

Fixed during the build (would have been unmapped): person card at 390 px pushed the page sideways (SM19, host
`align-self: stretch`); kbd hint on step 7 with no button (SM20); Alt+↓ on step 4 would have pressed Confirm
(SM21, shell `arrowsMove`). Improved beyond before: a WRAPPED bulk bar (1280 / 820 / 390 px) was covered by the toast
on the old screen too; the toast is now measured above it (SM22).

## 4b. Behaviour walk (same script, old and new server, same data) — identical

27 + 13 checks: landing on the first not-done step; deep link `?step=clocks`; the Settings opener (`openHub` with
`pb_wfs_step: "clocks"`); new blank shift, empty name → the guard refuses the move with "Give the shift a name.";
named → the next button saves through the guard and moves; a working-week day painted ("Saved") and flushed on the
move; step 3 tick → bulk bar → "Give a working week" drawer → Apply → "1 person now works “Office week”. Undo" →
Undo → "Undone. Their working weeks are back as they were." (table redrawn); Ctrl+A ticks 27 rows, Esc clears;
Ctrl+Enter inside the drawer does nothing; rules Confirm (refused with the same sentence on both); holidays and
clocks bar buttons (toasts "Holidays for 2026 confirmed: 0 days off." / "Clocks confirmed.", move on); step 7 (no
solid button); the person picker (chose Budi Santoso) and both sliders (pay example follows); "..." menu Grouped
tabs / Classic menu toasts. **All identical**; the only difference is the heading focus after a step change (W3).
New keys on the new screen only (W4): Ctrl+Enter with nothing focused moves on; Alt+↓ / Alt+↑ move; Ctrl+Enter on
step 4 presses Confirm; Alt+↓ on step 4 moves on without confirming; Ctrl+Enter with the "..." menu open does
nothing. Console errors 0 on both.

## 4c. Widths and languages

1180 / 1024 / 820 / 390: no sideways scroll except step 3 at 390 px (its 640 px table — the same on the old
screen); person card present and as wide as the side area at every width. 1024 identical to before; 1180 (three
columns at exactly 1180), 820 (two columns), 390 (static top bar, plain rail strip) follow the shell (W6).
Toast never covers the bulk bar at any width (before: covered at 820 and 390). Vietnamese and Indonesian checked
once each: rail headings and progress line in the shell's words ("BẮT BUỘC / TÙY CHỌN, CÓ GIÁ TRỊ MẶC ĐỊNH / HOÀN
TẤT", "WAJIB / OPSIONAL, DENGAN NILAI AWAL / SELESAI"); Workforce setup's own words unchanged ("Các bước thiết
lập", "Xem trên một người thật", "Hoàn tác", "Đóng"; "Langkah penyiapan", "Lihat pada orang sungguhan",
"Urungkan", "Tutup"). Vietnamese progress line spacing changes "Đã xong 4 / 7 bước" → "Đã xong 4/7 bước" (shell
catalogue); Indonesian identical.

## 4d. Add employee and Leave policies (shell changed in §0)

Same rail snapshot on both servers: Add employee step 1 (needs attention), step 1 done, step 3 (needs attention) —
the only difference is the current dot (number on indigo instead of triangle / tick); Leave policies new policy
step 1 — identical. Nothing else moved.

## Lines removed

`setup_studio.js` −101 / +113 (the toast placement, the move logic, progress/rail getters out; shell glue, the
primary/keys/lift helpers and docstrings in), `setup_studio.xml` −90 / +73, `setup_studio.scss` −97 / +26.
Catalogues: 2 msgids removed from `.pot`, `vi_VN.po`, `id_ID.po` ("Set up in this order", the progress line);
"Undo" moved to JS.

## Shell additions (all optional; Leave policies and Add employee unchanged)

§0: current dot rule (applies to all). P3: option `arrowsMove` (Alt+↓ = next step), toast `action.icon`, CSS
variable `--pbgs-toast-bottom` (default 28px). Tests `test_25` / new `test_27`.

## Deviations and why

1. **§0 is a new rule, not a restoration.** The handover says the original Add employee kept the current dot indigo
   with its number. At `27099d9e8` it did not: its `.is-done` / `.is-warn` dot rules came after `.is-cur` (a current
   done step showed the green tick, a current warn step its number on amber); Workforce setup's comment said the
   same ("indigo unless done or needs attention"). I built the explicit rule (always number on indigo), as the brief
   states it twice; to restore the true original instead, drop the template branch and move the CSS rule back.
2. **Grouping W2 follows the handover**: the server's step data has no required/optional flag.
3. **Toast lift measured** for a wrapped bulk bar (the fixed 92 / 158 px covered it before at narrow centre columns).
4. **Alt+↓ moves, never confirms** (`arrowsMove`), per W4's wording.
5. **Keys rest** while the "..." menu, a drawer or an inline question is open; bubble phase so step controls that
   handle Enter / arrows (shift fields, calendar, week grid, picker) keep them.
6. Small, not visible: an empty toast message shows nothing (was an empty pill; Undo summaries are never empty in the
   walk); the h1 focus ring rule gives the focused heading a 6 px radius (no outline, no background).
7. `.pbws-pv` keeps `display:flex` but gains `flex: none; align-self: stretch; min-width: 0` (SM15, SM19).

## Verified by running vs not

Ran: everything above, locally (headless browser over CDP, SM3), plus the release checks below. Not run: a real
keyboard in a headed browser (CDP key events); reduced motion in a browser; a busy spinner caught mid-flight (the
buttons and their spinner markup are unchanged; the walk saw the result of each press); publishing the roster on
step 7 (heavy, unchanged step code); the live browser check (architect's job).

## Release

`/opt/deploy-notes.md`: no open START (last entry SHELLMOVE P2 DONE). From the worktree at HEAD `f6809d6c4`
(= origin/19.1, fast-forward from `ca6aecc60`):
`WHO="Opus SHELLMOVE P3" tools/release.sh risky pb_guided_studio,pb_workforce_setup` → **RESULT: OK**
(unit `pbrel-20261201-225104-63362`, 22:51–22:53 UTC, nightly backups 3 h old, 5 upgrades EXIT=0 errors=0, crons
unchanged on all five, 135 s down). Installed on payobook, payobook_template, p0clone, rize, sudima:
`pb_guided_studio` 19.0.1.3.0 and `pb_workforce_setup` 19.0.1.9.0 (= manifests) — **`pb_workforce_setup` is
installed on all five databases**. Server module trees file-by-file identical to the commit (12 and 47 files, no
difference). 0 ERROR / CRITICAL / Traceback in the server log after the start. payobook.com, rize, sudima, p0clone
answer 200 (template: internal 200, public 404 as always). Nothing changed by hand anywhere; no test ran on the
server. Local scratch databases left (safe to drop): `sm3_before`, `sm3_after`, `sm3_ui_b`, `sm3_ui_a`,
`sm3_seed_b`, `sm3_seed_a` (walk user `demo.shellmove.walk@example.invalid` exists only there).

## Closing note for the programme

All three guided set-up screens now draw their page through `pb_guided_studio`. What still differs between them is
deliberate and lives in options: Add employee has Skip to the end, Enter-to-next-field, the leave dialog and its
stricter key rule (SM-R15); Leave policies has Saved, the shell's own header and a read-only mode; Workforce setup
has the "..." admin menu, three kinds of solid button, step guards on every move and Alt+↓ that never confirms.
Visual rules are now one set (grid, rail, dots, toast, breakpoints).

The Updates flow (`pb_updates`, `pbu-fl-`, ~1,230 lines of SCSS) is the last private copy. To follow it would need:
a two-column work area (no side column — a shell modifier such as `pbgs-work--two`), a third dot state (an "auto"
step with a wand icon), steps locked with a reason (`locked` + `lockHint` exist), an embedded mode with no top bar,
a Close button in the top bar (`top-extra`), its own Saved words ("Saved as a draft"), a first-step Cancel in the
footer, and per-view keyed stages (it keys `main`, the shell keys the step body). Its kbd hint and Ctrl+Enter match
the shell already.
