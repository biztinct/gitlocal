# SETTINGSFLOW TIDY 2 — Contracts/Group Vietnamese, screen-owned grey text (handover)

Architect: Fable, 2026-12-09 ~9:05 am Sydney. Builder: one Opus agent, one release. Owner decisions (9 Dec, 9:03 am):
fix the Contracts and Group Vietnamese; keep "Xưởng quy trình" as the Vietnamese name of Workflow Studio; darken the
grey labels inside Add employee and Workforce set-up. Read first: `SETTINGSFLOW_LEDGER.md` **SF90, SF94, SF95, SF96**
(the facts for this phase — do not re-derive), `SETTINGSFLOW_TIDY_REPORT.md`, and `AGENTS.md` (binding; note the new
rule "One combined release per window").

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (fetch + rebase on
`origin/19.1` first; it is at `a0f89e5c6`).

## 0. Standing rules
- "Odoo" never in a user-visible string (incl. `.po` msgstr). Technical ids unchanged.
- No markup change to Add employee / Workforce set-up / Leave policies — colour only (SF-R9).
- No live data change. Never `abm`, never force-push, never `OWNER_APPROVED_RELEASE`, never `rsync --delete` into the
  addons root. Public repo: stage only your files. Never write the QA password anywhere. Delete every screenshot.
- Release hours Mon–Fri 01:00–12:59 / Sat–Sun Sydney; if closed: row "Ready — waiting for release hours", push, report,
  stop. Storage tidy-up holding the lock (SF66): wait, never stop it.
- **Combined release (owner rule 2026-12-09):** when you release, take every OTHER row in `docs/deploy/PENDING.md` marked
  ready (no hold, commits on `origin/19.1`), work out its modules (incl. `pb_learn` and anything its commits touch), and
  release them all in one run; move each to Released after verifying. Say in the report which rows you carried.

## 1. Scope
| # | Fix | Facts |
|---|---|---|
| 1 | Contracts and Group: every existing Vietnamese entry reaches the screen. Rebuild `pb_contracts/i18n/pb_contracts.pot` and `pb_group/i18n/pb_group.pot` so they hold every translatable term of the module (export from a local DB with the module installed, or remove the partial `.pot` if a complete one cannot be built — choose, say why). Then make sure `vi_VN.po` entries are not obsolete against it, have the right `odoo-python` / `odoo-javascript` flags and occurrences, and fill any term with no Vietnamese in the tone of the existing file. | SF90: count with `len({r['src'] for r in PoFileReader(open(po,'rb'))})` before and after; target = every non-empty entry readable. Check the other `pb_*` modules for the same partial-`.pot` trap with that count and list any (fix only if trivial; otherwise report). |
| 2 | Screen-owned grey text at ≥ 4.5:1 in Workforce set-up (`pb_workforce_setup`) and Add employee (`pb_new_hire`): the list in SF94. Use the shell's `--pbgs-quiet` approach (or the screen's own token) so a light page gets darker grey; colour only. | SF94 list; measure with the SF96-aware parser (handles `color(srgb …)`). |
| 3 | Workflow Studio's Vietnamese name stays "Xưởng quy trình" (owner). Make Learn's practice copy agree: `practice-data.js` `B("Workflow Studio", "Workflow Studio")` → Vietnamese "Xưởng quy trình" (one line, `pb_learn`). | SF95. |

Non-goals: any English wording change; any other screen.

## 2. Tests
T1 `pb_contracts` and `pb_group`: a test that every msgid in `vi_VN.po` with a msgstr is readable by `PoFileReader` (not
   obsolete) and a sample of 5 terms per module resolves to Vietnamese under `lang=vi_VN` after load.
T2 parse clean for every touched `.po`/`.pot`; no "Odoo" in any msgstr added.
T3 Add employee / Workforce set-up / Leave policies markup unchanged (existing byte check).
Run touched suites before/after; report the failing-name diff (no new failing name).

## 3. Walks (local first; server test copy `ops/claude_clone.sh` because item 2 is styling — SF51/SF52)
W1 Vietnamese reader: Contracts board + a contract panel, Group room — no English left where a translation exists.
W2 Contrast ≥ 4.5:1 on the SF94 elements in both screens (1440 and 700 px); nothing moved.
W3 Learn practice Settings in Vietnamese shows "Xưởng quy trình". W4 console clean. Delete screenshots.

## 4. Release
PENDING row on `19.1` ("Contracts and Group in Vietnamese; clearer grey labels in Add employee and Workforce set-up —
In preparation") at start; ready after §3; in hours `WHO="Opus SETTINGSFLOW tidy2" tools/release.sh normal "<mods>"
"<mods>"` with your modules plus every other ready row's modules (§0); bump each touched manifest; verify all five DBs
(versions, byte-identical trees, clean log after restart) and the four public sign-in pages; move rows to Released.

## 5. Report — `SETTINGSFLOW_TIDY2_REPORT.md`
Commits; tests before/after; per item done/left; other modules found with a partial `.pot`; rows carried; release time +
versions or "waiting for hours"; new gotchas (SF97+) in the ledger.
