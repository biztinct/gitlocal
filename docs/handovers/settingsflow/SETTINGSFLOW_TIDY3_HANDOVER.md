# SETTINGSFLOW TIDY 3 — hidden Vietnamese on the main screens, teal labels, "Back to Settings" (handover)

Architect: Fable, 2026-12-09 ~10:30 am Sydney. Builder: one Opus agent, one release. Owner decisions (9 Dec, 10:28 am):
fix the hidden Vietnamese **on the main screens only** (NOT the six older country add-ons — pb_hr_payroll_cambodia,
_india, _indonesia, _malaysia, _singapore, _thailand: leave them); darken the faint teal labels/badges in Add employee.
Read first: `SETTINGSFLOW_LEDGER.md` **SF90, SF97, SF98, SF99, SF100** (your facts — SF100 is the module list),
`SETTINGSFLOW_TIDY2_REPORT.md` (method that worked: full `.pot` export, dynamic labels to `_lt`, msgid flags), and
`AGENTS.md` (binding; "One combined release per window").

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (fetch + rebase on
`origin/19.1` first; it is at `362b3b6f9`).

## 0. Standing rules
- "Odoo" never in a user-visible string (incl. `.po` msgstr). Technical ids unchanged. English wording unchanged.
- Colour only for item 3 (no markup change; Add employee / Workforce set-up / Leave policies markup byte-identical).
- No live data change. Never `abm`, never force-push, never `OWNER_APPROVED_RELEASE`, never `rsync --delete` into the
  addons root. Public repo: stage only your files. Never write the QA password anywhere. Delete every screenshot.
- Release hours Mon–Fri 01:00–12:59 / Sat–Sun Sydney. Allow ~15 min for the release; if it cannot finish before 12:59,
  mark the row "Ready — waiting for release hours", push, report, stop (the next window opens 1 am Thursday).
  Storage tidy-up holding the lock (SF66): wait, never stop it.
- Combined release: take every other ready row in `docs/deploy/PENDING.md` (no hold, commits on `origin/19.1`) in the
  same run; move each to Released after verifying.

## 1. Scope
| # | Fix | Facts |
|---|---|---|
| 1 | **Partial `.pot`** (SF100 a): pb_budget, pb_pay, pb_approval_config, pb_form_studio, pb_form_studio_people, pb_settings — every Vietnamese entry that matches a term still in the code reaches the screen. Same method as tidy 2: full export, dynamic labels moved to `_lt` at the definition (SF97; pb_pay band fact labels named in SF100), missing words filled in the file's tone, obsolete words dropped. | SF90 count one-liner before/after per module. pb_pay is large and live-critical: translations only — no logic change beyond moving label strings into `_lt`. |
| 2 | **Entries with no location line** (SF100 b) in the main-screen modules: biz_approval_workflow, biz_access, pb_budget, pb_people_advanced, pb_close, pb_govt_reports, pb_statutory, and the others SF100 lists EXCEPT the six country add-ons. Give each entry its real occurrence (`#:` line with the right `odoo-python` / `odoo-javascript` / `code:` reference, as an export writes it) so PoFileReader yields it, or drop it if the term no longer exists in the code. | `pb_hr_payroll_vietnam` is a main module (Vietnam is live) — include it. |
| 3 | **Teal labels/badges in Add employee** read 3.56–4.12:1 → ≥ 4.5:1 with a slightly deeper teal (same hue). Colour only. Check the same teal tokens wherever else Add employee's kit uses them. | tidy 2 report item 2; SF98 measuring rules. |
| 4 | **"Back to Settings" crumb** shows "Settings" in English for a Vietnamese reader on the Group room (and wherever the shared navigation draws it). Find the shared code that writes it and give it a translation path. | tidy 2 report "For the architect". |

Non-goals: the six older country add-ons; any English wording change; any screen not listed.

## 2. Tests
T1 per module in items 1–2: every msgid with a msgstr in `vi_VN.po` is yielded by `PoFileReader` (no obsolete, no
   location-less entry left); parse clean; no "Odoo" in any msgstr. A sample of terms per module resolves to Vietnamese
   under `lang=vi_VN`.
T2 pb_pay and pb_budget suites pass as before (failing-name diff — no new name).
T3 Add employee / Workforce set-up / Leave policies markup unchanged (existing byte check).
Run touched suites before/after (run both sides from the same addons layout this time so the diff is clean).

## 3. Walks (local first; then the server test copy `ops/claude_clone.sh` — item 3 is styling; SF51/SF52)
W1 Vietnamese reader: Pay bands / pay screens, Budget, the Approval Matrix, Form builder (field library), Access screen,
   Close, Government reports, Insurance & Tax, the Group room crumb — no English where a translation exists.
W2 Add employee teal text ≥ 4.5:1 (SF98 method), 1440 and 700 px; nothing moved. W3 console clean. Delete screenshots.

## 4. Release
PENDING row on `19.1` at start ("Vietnamese on the main screens; clearer teal labels in Add employee — In
preparation"); ready after §3; in hours `WHO="Opus SETTINGSFLOW tidy3" tools/release.sh normal "<mods>" "<mods>"` plus
every other ready row; bump each touched manifest; verify all five DBs (versions, byte-identical trees, clean log after
restart, four public sign-in pages); move rows to Released.

## 5. Report — `SETTINGSFLOW_TIDY3_REPORT.md`
Commits; tests before/after; per module counts before/after; per item done/left; rows carried; release time + versions
or "waiting for hours"; new gotchas (SF101+) in the ledger.
