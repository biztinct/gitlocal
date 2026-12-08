# SETTINGSFLOW TIDY — the five small leftovers (handover)

Architect: Fable, 2026-12-09 ~1:50 am Sydney. Builder: one Opus agent, one release. Owner asked: "fix the small
leftovers too". Read first: `SETTINGSFLOW_PROGRAM.md` (§ Programme state lists them), `SETTINGSFLOW_LEDGER.md`
(SF-R1…R18, SF1–SF80+), `SETTINGSFLOW_REVIEWFIX_REPORT.md` (finding 4 = how a JS word is made translatable; finding 5 =
how an approval kind label gets a translation path), and `AGENTS.md` (binding: release hours, PENDING log, testing).

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (fetch + fast-forward
or rebase on `origin/19.1` first; it was at `cd1fd3204`).

## 0. Standing rules
- White-label: "Odoo" never in a user-visible string (UI, toasts, help, `.po` msgstr). Technical ids unchanged.
- Shell changes additive (SF-R9): Add employee / Leave policies / Workforce setup keep the same markup; a colour token
  change for contrast is allowed and is the point of item 3.
- No live data change, except what item 5's code does when a person presses Remove demo people (nobody presses it on a
  live site in this phase). Never `abm`, never force-push, never `OWNER_APPROVED_RELEASE`.
- Releases only Mon–Fri 01:00–12:59 / Sat–Sun Sydney. If closed when ready: PENDING row "Ready — waiting for release
  hours", push, report, stop. Watch for the storage tidy-up holding the release lock (SF66): wait, never stop it.
- Never write the QA password anywhere. Delete every screenshot you make.

## 1. Scope — five items
| # | What the owner sees today | Fix | Starting facts (a map, verify) |
|---|---|---|---|
| 1 | Vietnamese readers see the step names "Attendance connectors" (Workforce › Settings) and "Workflow Studio" (main Settings rail) in English. | Find where each step's title is drawn and give it a working Vietnamese translation (msgid present with the right `#. odoo-javascript`/`odoo-python` flag and occurrence in the owning module's `.pot` and `vi_VN.po`; SF16). Sweep: every step title and lead line in the main and menu Settings rails in Vietnamese — list any other English one and fix it too. | `pb_clock/static/src/js/connector_settings.js:12` has `_t("Attendance connectors")`; step words also in `pb_settings/static/src/js/settings_studio.js` / `workspace_settings.js`. |
| 2 | Approval kinds from other modules show their label in English for Vietnamese readers (only "Archive or bring back a band" was fixed). | Clone the finding-5 fix (`pb_pay/models/bands_approval.py`: `_lt` in `KIND_WORDS`, `_proposal_kind_label` / `_approval_capabilities` overridden) into each module that registers a kind label as a plain string; pot + vi_VN entries. | Modules with kind words: `pb_new_hire`, `pb_tenants`, `pb_govt_reports`, `pb_hr_payroll_formula` (statutory, schememap, demo, mapping, tax table), `pb_close`, `pb_comp_ben`, `pb_contracts`, `pb_people_advanced`; base in `biz_approval_workflow/models/proposal.py`. If one module's fix is risky or large, leave it and say why. |
| 3 | The "to do" status line under a step in the guided rail (seen in Workforce set-up) is a faint grey at 4.41:1 contrast (below 4.5). | Darken that status line (and any other small text in the shell measured below 4.5:1 on its background) to ≥ 4.5:1 without changing markup. Prefer a targeted rule over changing `--pbgs-faint` for everything; measure before/after. | `pb_guided_studio/static/src/scss/guided_studio.scss` L4 `--pbgs-faint: #94A0B4`, L120 `.pbgs-step.is-soon small`. P8c report W5 measured "todo 4.41". |
| 4 | Calendar › Personal connections (shown inside Settings) has no Vietnamese. | Add Vietnamese for every word that screen draws (pot + vi_VN in `pb_hiring`, correct flags). Natural, plain Vietnamese in the tone of the existing `vi_VN.po`. | `pb_hiring/static/src/js/shared_calendar.js` (`connectionsOnly`), `pb_hiring/i18n/vi_VN.po` (large file: append, SF57). |
| 5 | Remove demo people, done by someone who is not a Time Off administrator, leaves 3 refused leave requests behind and shows the stock message "Refused Time-Off requests can only be deleted by Administrators". | Removal of DEMO records only must succeed: remove the demo world's leave requests in a way that does not need the remover to be a Time Off admin (e.g. `sudo()` limited to the demo records the remover is already allowed to remove), never widening to non-demo data. The stock message must not appear. Test it with a non-Time-Off-admin user. | `pb_demo_seed/models/demo_seed.py:493` `action_remove`; SF47 (on non-demo databases the button files an approval instead — keep that). Owner rule: keep demo data on payobook — nothing is pressed live. |

Non-goals: the Open buttons that stay on purpose ("Original application settings", the main-page Hiring group, the five
hidden attendance-calculation steps); any wording change in English; any new screen.

## 2. Tests
T1 item 1 + 4: PoFileReader parse clean on every touched `.po`/`.pot`; a test that the listed msgids exist in vi_VN
   with a non-empty msgstr and the right flag.
T2 item 2: per module, the kind label resolves to Vietnamese under `lang=vi_VN` (table-driven).
T3 item 3: static check that the targeted rule's colour is ≥ 4.5:1 on the rail background (or measure in the walk).
T4 item 5: a non-Time-Off-admin user who may remove demo people removes a demo world that has refused leave requests →
   none left, no error; a non-demo leave request of the same kind is untouched; the approval path on non-demo DBs unchanged.
T5 no "Odoo" in any new user-visible string.
Run touched suites before/after; report the failing-name diff (no new failing name).

## 3. Walks (local copy first; server test copy `ops/claude_clone.sh` because item 3 changes styling — SF51/SF52)
W1 Vietnamese: Workforce › Settings and main Settings rails, Calendar › Personal connections, one approval of a fixed kind.
W2 Workforce set-up rail contrast measured ≥ 4.5:1; Add employee and Leave policies still look the same otherwise.
W3 Remove demo people as a non-Time-Off-admin on a local `…_walk` copy: succeeds, no stock message.
W4 Console clean. Delete every screenshot.

## 4. Release
PENDING row on `19.1` ("Settings tidy-up: Vietnamese words, approval labels, rail contrast, demo removal — In
preparation") when you start; ready after §3; in hours `WHO="Opus SETTINGSFLOW tidy" tools/release.sh normal "<mods>"
"<mods>"` (only modules you changed); verify all five DBs (versions, byte-identical trees, clean log), look-only check on
payobook.com (nothing pressed); move the row to Released. Bump each touched module's manifest version.

## 5. Report — `SETTINGSFLOW_TIDY_REPORT.md`
Commits; tests before/after; T/W results; per item what changed and anything left (with why); release time + versions or
"waiting for hours"; new gotchas in the ledger.
