# SETTINGSFLOW TIDY — the five small leftovers (report)

Builder: Opus, 9 December 2026 (Sydney), one session. Spec: `SETTINGSFLOW_TIDY_HANDOVER.md`.
Worktree `gitlocal-worktrees/settingsflow`, branch `settingsflow`, rebased on `origin/19.1` (`f6439019a`), pushed to `19.1`.

## Commits

| Commit | What |
|---|---|
| `0375e5b19` | PENDING row "In preparation" |
| `9d4430cbe` | Item 1 + 4: Vietnamese step titles (pb_clock, pb_lifecycle) and the Calendar connection / provider screens (pb_hiring) |
| `64841496a` | Item 2: approval request kinds in the reader's language (10 modules) |
| `023df4761` | Item 3: shell small text at ≥ 4.5:1 (pb_guided_studio) |
| `532b7b281` | Item 5: Remove demo people takes the world's own leave requests; the panel's messages in Vietnamese |
| `ec33a1822` | Test fixes found by the full run (T4 sets "refused" plainly; provider names in pb_hiring's catalogue) |
| `9b19f4cca` | Ledger SF90–SF95; PENDING "Ready" |
| (this commit) | this report; PENDING moved to Released |

Versions: pb_clock 19.0.1.6.4, pb_lifecycle 19.0.1.22.3, pb_hiring 19.0.2.31.8, pb_demo_seed 19.0.1.4.1, pb_tenants 19.0.2.5.4,
pb_govt_reports 19.0.1.4.4, pb_hr_payroll_formula 19.0.1.176.2, pb_close 19.0.1.3.1, pb_comp_ben 19.0.1.8.1, pb_contracts 19.0.1.17.3,
pb_people_advanced 19.0.1.2.1, pb_pay 19.0.3.10.3, pb_group 19.0.2.1.4, pb_probation 19.0.1.6.1, pb_guided_studio 19.0.1.9.2.

## Per item

| # | Done | What changed | Left (why) |
|---|---|---|---|
| 1 | yes | `pb_clock` vi_VN: "Attendance connectors" → "Kết nối chấm công" (+ its blurb and line), `odoo-javascript`, occurrence `connector_settings.js`. `pb_lifecycle` vi_VN: "Workflow Studio" → "Xưởng quy trình" (as "Formula Studio" → "Xưởng công thức"), the 8 Vietnamese sentences that name it changed with it, and the action's name gets the same word (`model:ir.actions.client` occurrence). Sweep: every step title and status line of the main Settings rail (22–23 steps) and all 11 menu Settings pages read in Vietnamese on the local copy and on the server copy; a static sweep of every Settings card label found two more English titles, "Calendar providers" and "Calendars" (pb_hiring), fixed under item 4. | The iframe Workflow Studio app's own header (shown only outside Payobook) and Learn's practice copy (`practice-data.js`, Codex's file) still say "Workflow Studio" (SF95). Card `sub` lines of Demo data and Announcements have no Vietnamese, but the rail never shows them (the step's own words win). |
| 2 | yes | The `pb_pay` `band_active` pattern cloned: `_lt` `KIND_WORDS` + `_proposal_kind_label` / `_approval_capabilities` overrides in pb_pay (all 11 kinds), pb_tenants (9), pb_govt_reports (1), pb_hr_payroll_formula (statutory 10, country tax 2, demo 3, mapping 5; schememap already had `_()` words and gained the kind-list override), pb_close, pb_comp_ben, pb_contracts, pb_people_advanced (2), pb_group (4), pb_probation (3). Vietnamese entries with `odoo-python` + occurrence, and in the `.pot` where one exists (pb_pay, pb_group, pb_contracts). | `pb_new_hire` registers no kind labels (its approval kinds are `pb_people_advanced`'s "newhire", done). Stored request titles stay in the proposer's language; `pb_probation` / `pb_hr_payroll_vietnam` build them from the plain labels (SF92). `pb_scheme_map` loses "Undo a pay scheme fill" from the Approval Matrix kind list (two extensions overwrite each other's label dict; pre-existing, SF92). |
| 3 | yes | `--pbgs-quiet` = muted mixed 15 % toward ink (light: 5.26 on the canvas, 4.91 on the rail hover; dark Hiring theme: 7.1+) for the shell's own small text: the "to do" status line, the "soon" line, step numbers, rail headings, labels, chips, the ghost Back button, "optional", "not set", the question's lead. Colour only. | Grey text the SCREENS own (not the shell) still measures below 4.5 — Workforce set-up `pbws-*` and Add employee `pbnh-*` (list in SF94). Fixing them means changing those two screens' styles; not in this item's scope. |
| 4 | yes | pb_hiring vi_VN: every word Calendar › Connect and Calendar providers draw (template text, placeholders, status words, sign-in panel, notifications and sync messages — 80 entries). English literals inside template expressions (sign-in buttons, "Continue to …", the region label, the provider status / secret placeholder / Save label) moved to `_t` in `signInWords` / `adminWords`; English unchanged. | The rest of the Calendar (My calendar, Leave calendar, Find a time) is still English for Vietnamese readers — not on the Settings page, out of scope. |
| 5 | yes | `pb_demo_seed.remove_demo`: rows of the world's own register whose model is `hr.leave` are deleted as the system user (`with_user(SUPERUSER_ID)`), because the stock Time Off rule checks the person, not `sudo` (SF91). Nothing outside the register is reached. Non-demo databases still file an approval request (unchanged). The panel's titles and messages ("Demo data removed", "mostly removed", the counts) got Vietnamese. | — |

## Tests (local, `~/odoo19`, copies of `sf_p8c_base`)

Command per side: `-u <the 15 modules> --test-tags /<each of the 15>`; before = `origin/19.1` at `0375e5b19`, after = this branch.

| | Before | After (full run) |
|---|---|---|
| Tests run | 2437 | 2444 |
| Failed / errors | 26 / 5 | 28 / 7 |

New failing names in the full after-run: 4.
- `TestTidyLeaveRemoval.test_t4…` ×2 (errors) and `TestTidyVietnamese.test_t4_calendar…` — my own new tests: T4 used `action_refuse`, which this database's approval engine intercepts ("This step is not waiting for you"); T1/T4 lacked "Google Calendar" / "Microsoft 365" in pb_hiring's own catalogue. Fixed in `ec33a1822`; re-run: all pass.
- `TestPayBands.test_tidy_t2_people_between_names_exactly_the_people_in_that_slice` (pb_pay, an older test, not about kind labels) failed once in the 15-module run; it passes alone on both code versions and in a full `/pb_pay,/pb_demo_seed` re-run on the after copy (163 tests, only the two known failures). Order-dependent on data other suites leave; not caused by this change.
- No other name differs; nothing disappeared from the failing list. The pre-existing failures are unchanged (pb_clock HTTP, pb_hiring privacy/offer, pb_tenants alerts, pb_hr_payroll_formula code rename / rd49, pb_pay `test_t4c`, pb_lifecycle `test_wf2p5b_p1_english_is_byte_identical`, …).

| Test | Result |
|---|---|
| T1 `pb_hiring` `test_tidy_vietnamese.test_t1*`: the five step words in vi_VN, browser flag, not English; "Workflow Studio" left in no Vietnamese sentence | pass |
| T2 `pb_pay` `test_tidy_kind_labels`: every installed proposal model, every kind, Vietnamese on the request and in the kind list | pass |
| T3 `pb_guided_studio` `test_35`: the rule is there; the mixed colour ≥ 4.5 on white, soft, canvas, line2, hover, and on the dark theme | pass |
| T4 `pb_demo_seed` `test_tidy_leave_removal`: a platform admin who is not a Time Off user removes a world with 3 refused (past) requests → "Demo data removed", none left; a refused request of the same kind not on the register untouched; with a non-demo database the button asks for approval and nothing goes | pass |
| T5 no "Odoo" in any added string (diff grep + every T1/T2/T4 check) | pass |
| `.po` / `.pot` of the 14 touched modules read with `PoFileReader` / polib | clean |

## Walks

Local `sf_tidy_walk` (copy of `sf_p8c_ui`, Vietnamese walk user `platform.recovery`, run-time password deleted), headless shell over CDP.

| # | Local | Server copy (`claude_clone`, p0clone) |
|---|---|---|
| W1 | Main Settings (23 steps) and the 11 menu pages in "Later on": no English title or status line; "Xưởng quy trình", "Kết nối chấm công", "Nhà cung cấp lịch". Calendar › Kết nối cá nhân and Nhà cung cấp lịch inside Settings: no English word. Approval Matrix kind lists (pay bands, contracts, money policy, mappings, monthly close, new hire, filing) in Vietnamese | same rails (22 steps main), same kind lists incl. statutory |
| W2 | Shell text before → after (rendered pixels' colours on their real background): "to do" status line 4.41 → 5.36, rail headings 2.45 → 5.36, step number 4.18 → 5.08, grey chip 4.18 → 5.08, ghost Back 4.41 → 5.36, the question's lead 5.36 (Leave policies), on Workforce set-up, Add employee and Leave policies at 1440 px; the rule changes colour only, so layout is untouched | the copy's measuring script skipped colours written as `color(srgb …)` (the form `color-mix` computes to), so it only proved that no OTHER shell text is below 4.5; the shell colours themselves are the same compiled rule as locally |
| W3 | As the walk user (system admin, no Time Off role): Add demo people → 3 leave requests registered; Settings › Dữ liệu mẫu › Xóa người mẫu → confirm → "Đã xóa dữ liệu mẫu", 0 people, the 3 requests gone, no stock message. Done twice (before and after the Vietnamese messages) | not installed on p0clone |
| W4 | Console: 0 errors/warnings on every walk | two warnings "could not read the period state": the walk user has no payroll role on the copy (AccessError on pay runs in the copy's log) — environment |

Server copy: `up` 21:03–21:07 UTC, upgrade 0 ERROR/CRITICAL, versions as above; the walk user got a password (stdin), Vietnamese and the attendance / HR / Time Off roles on the copy only; `drop` 21:15 UTC; every START has its DONE. No screenshots were taken.

## Release

**Released 9 December 2026, 8:48 am Sydney** (release `pbrel-20261208-213814-56572`, commit `9b19f4cca`, RESULT OK, 586 s down /
612 s total). Five upgrades EXIT 0 with 0 errors (payobook 142 s, the others ~105 s); jobs 64 / 42 / 51 / 94 / 92 before = after;
the 15 module trees byte-identical with the commit; every version above installed on every database that has the module
(pb_tenants only on payobook, pb_demo_seed on payobook and rize); server log after the restart: 0 ERROR / CRITICAL lines;
payobook.com, rize and sudima login pages 200; payobook.com's Vietnamese word list (public, read-only) serves "Kết nối chấm công",
"Xưởng quy trình", "Nhà cung cấp lịch", "Kết nối lịch của bạn", "Đăng nhập bằng Google". Screens on payobook.com were not opened:
this agent has no login there (nothing pressed either way). Command:
`WHO="Opus SETTINGSFLOW tidy" tools/release.sh normal "<the 15 modules>" "<the 15 modules>"`.
It also carried Codex's queued, already-checked changes on 19.1 in three of these modules: Time clocks help (pb_clock), the
Government reports part of the field help (pb_govt_reports), and the LinkedIn feed + leave-in-Calendar changes (pb_hiring) — the two
Hiring rows moved to Released, the other two marked "went out in part". The owner's "one combined release per window" rule
(AGENTS.md, written 8:43 am) arrived while this release was running (started 8:38 am): the remaining ready rows (Add employee help,
field help on nine screens, Time clocks help's Learn part) were not added and wait for the next combined release.

## New gotchas (ledger)

SF90 a partial `.pot` hides most of a module's Vietnamese (pb_contracts: 11 of 349 entries reach a screen; pb_group 336 of 380) —
**the architect should decide whether to fix it** (regenerate or delete those `.pot` files); SF91 stock Time Off delete checks the
person, not sudo; SF92 the kind-label pattern and the pb_scheme_map label-dict overwrite; SF93 English literals in OWL expressions are
never translated; SF94 the contrast token and the screen-owned grey text left; SF95 the Workflow Studio name.
