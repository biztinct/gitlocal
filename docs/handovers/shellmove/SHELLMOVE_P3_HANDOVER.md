# SHELLMOVE P3 — Workforce setup moves onto the shared shell and adopts the standard look

Owner ruling 2026-12-02 (asked: may Workforce setup pick up the standard look, small visible changes, or stay as it
is?): **"Adopt the standard."** What the screen DOES must not change.

Read first, in order: `SHELLMOVE_LEDGER.md` (all SM gotchas and rulings), `SHELLMOVE_P2_REPORT.md` ("For P3" and
the shell additions), `SHELLMOVE_P1_REPORT.md` (shell API table), `SHELLMOVE_FACTS.md` section C + the WS column of
section D + S114–S124 (verified at `27099d9e8`; re-check line numbers), `docs/design/GUIDED_STUDIO_STANDARD.md`,
`docs/handovers/wfsetup/WFSETUP_LEDGER.md` (gotchas WS1–WS50 bind). Work only in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/shellmove`; `git fetch` and bring the branch up to `origin/19.1`
first; fetch + rebase before every commit.

Standing rules: "Odoo" never in a user-visible string; English + vi_VN + id_ID for any new string; shell strings
never contain leave / pay / employee / policy; Lucide icons, no emoji; never restyle a `pbgs-` class from a
screen's stylesheet (add a generic optional modifier to the shell, default = today's behaviour for the other two
screens); no credentials in the repo; never `abm`; nothing changed by hand on rize or sudima; tests local only.

## 0. First, one shell correction (seen by the architect on the live Add employee screen after P2)

On the original Add employee screen the CURRENT step's dot was always the indigo dot with its number, whatever the
step's state (S36: "current primary/white"). Since P2 a current step in the warn state shows the amber triangle, so
the current step is no longer marked in indigo. Restore the original: **the current step's dot always shows its
number on indigo; done / warn icons and colours apply only to steps that are not current.** Check what the three
screens did before (Add employee at `27099d9e8`; Leave policies as released in LEAVEPOLICY) and make the shell
match Add employee's original; if Leave policies then changes for a current warn/done step, that is accepted (it is
the standard). Separate commit, "SHELLMOVE: current step keeps its indigo number".

## 1. Goal

`pb_workforce_setup`'s studio stops carrying its own page chrome and renders through `GuidedStudio` /
`useGuidedStudio`, exactly as Add employee does since P2 (clone that adoption: `pb_new_hire/static/src/js/
new_hire_studio.js` + `xml` at HEAD are the precedent). Step content, the preview panel's content, all drawers and
all server code do not change.

## 2. What changes on screen (allowed — the standard) and what must not

Allowed, list each in the report with a before/after measurement:
- W1 grid 236 / 1fr / 328 (was 232 / 320), top bar gap 12, progress bar 110 px (S106, S108).
- W2 rail grouped under the standard headings. Grouping: `required` = shifts, weeks, people, rules; `optional` =
  holidays, clocks; `finish` = live. If the server's own step data marks which steps are needed to go live
  differently, follow the server and say so.
- W3 step-change rise and heading focus after a step change; smooth scroll kept.
- W4 `Ctrl/⌘+Enter` runs the visible primary button (hint shown beside it), `Alt+↓/↑` move between steps.
- W5 rail buttons are dimmed while a step is saving on the way out (S97).
- W6 the side card scrolls inside the shell's side column with the standard height rule; standard breakpoints
  1179 / 759 for the chrome (the step content's own rules at 1040 / 820 / 600 stay).
- W7 toast takes the standard look and place; **it must not cover step 3's bulk action bar** (S112) — if it would,
  add a generic optional offset to the shell. Undo keeps working exactly (S102, WS48).
- W8 a step that needs attention and is not current shows the triangle.

Must NOT change: every word on screen (English), every step's content and behaviour, the three kinds of primary
button (next step / Confirm / a step's own bar action with its icon, spinner and busy state — S98; use the
`primary` slot), the admin "…" menu (`top-extra` slot, S104), the `HubBackChip` (`back` slot), the crumb with the
company name (`crumb` slot, S106), landing on the first not-done step and every way in (S96), step guards flushing
unsaved edits before a move (S97: `onLeaveStep` awaits every registered guard; a falsy result stays), the rail
status coming from the server (S95), the loading skeleton and error card (`skeleton` / `state` slots), no "Saved"
indicator and no "Skip to the end" (`showSaved=false`, `skip={show:false}`), no leave-without-saving dialog (none
today, S100), step 3's own Ctrl+A handler (S99), the `api` object and its ~70 call sites in the step files (S103 —
keep its method names and signatures; delegate inside).

Binding details: root `rootClass="'pbws'"` so `--pbws-*` tokens and step CSS keep working; `header=false` (steps
keep their own headers, S110); keep the literal `key: "x", n: N` step entries in `setup_studio.js` (S94, test);
keep the registry lines where the static tests expect them (S115); one side card → `asideClass="'pbgs-side--one'"`
with `flex: none` on the card (SM15); bookkeeping on step change goes in `onSelect` (SM13, SM14); copy the narrowed
focus-ring rule and do not delete a base rule that step content or another module still uses (SM10) — grep each
class before deleting it from `setup_studio.scss`. Add `pb_guided_studio` to `depends`; bump versions.

## 3. Tests (local only)

Baseline then after: full suites of `pb_workforce_setup` (100), `pb_guided_studio`, `pb_new_hire`, `pb_leave_setup`,
plus any module whose tests exercise Workforce setup (check `pb_clock`, `pb_workforce_workspace`). Only baseline
failures may remain; name them.

## 4. Browser proof (local copy, console open)

a. Before/after on the same database copy at 1440 and 1280, all 7 steps + loading + error + toast with Undo + the
   "…" menu: every difference listed and mapped to W1–W8; any other difference is a defect to fix.
b. Behaviour walk, same script old vs new: each step's main action (add a shift, build a week, assign people incl.
   bulk bar + Undo, confirm rules, holidays, clocks, go live state), a guard refusing a move, each kind of primary
   button, landing step, deep link `?step=clocks`, the opener from Settings (S114), the preview panel's person
   picker and sliders. Identical results.
c. Widths 1180, 1024, 820, 390; vi_VN and id_ID once each.
d. Add employee and Leave policies quick walks (the shell changed in section 0): current step shows the indigo
   number; nothing else moved.

## 5. Commit, release

Commits: section 0 shell commit; "SHELLMOVE P3: Workforce setup renders through the shared shell". Append rulings
W1–W8 and new gotchas to `SHELLMOVE_LEDGER.md`; update `docs/design/GUIDED_STUDIO_STANDARD.md` section 9 to say all
three screens now use the shell and only the Updates flow (`pbu-fl-`) remains on its own copy. Rebase, rerun,
merge into `19.1` without rewriting history, push. Check `/opt/deploy-notes.md` (ssh `Payobook19v2`); a START
without DONE → wait up to 20 minutes, then stop and report. From a checkout whose HEAD is the merged commit:

    WHO="Opus SHELLMOVE P3" tools/release.sh risky pb_guided_studio,pb_workforce_setup

(add other modules only if you changed them). Do NOT release unless only baseline failures remain, 4a shows no
unmapped difference and 4b is identical. Not `OK` → stop and report; do not improvise. Verify: trees byte-identical
to the commit; installed version = manifest on every database where each module is installed (payobook,
payobook_template, p0clone, rize, sudima — report where `pb_workforce_setup` is installed); no new
ERROR/Traceback; sites answer 200. Never type or store a password; the architect does the live browser check.

## 6. Report back (final message + `SHELLMOVE_P3_REPORT.md`, committed)

Commits; tests before/after per module, non-baseline failures named; the difference list W1–W8 with measurements
and anything fixed; lines removed; shell additions; deviations and why; verified by running versus not; release
result line; and a short closing note for the programme: what still differs between the three screens and what
the Updates flow would need to follow.
