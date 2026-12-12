# SETTINGSFLOW TIDY 3 — hidden Vietnamese on the main screens, teal labels, "Back to Settings" (report)

Builder: Opus, 9 December 2026 (Sydney), one session. Spec: `SETTINGSFLOW_TIDY3_HANDOVER.md`.
Worktree `gitlocal-worktrees/settingsflow`, branch `settingsflow`, on `origin/19.1`, pushed to `19.1`.

## Commits

| Commit | What |
|---|---|
| `8f7eb11e3` | PENDING row "In preparation" |
| `929b9896c` | Item 3: Add employee teal one shade deeper (same hue), test `test_tidy3_teal_text_reads_at_4_5` |
| `72ac313d0` | Item 4: back chip says "Settings" / "People" in the reader's language (pb_hub `backWord`) |
| `56836bf3b` | Items 1–2: every Vietnamese entry of the 21 main-screen modules readable; pb_pay band words to `_lt`; pb_statutory Yes/No; fills; T1 test `pb_settings/tests/test_tidy3_vietnamese.py`; manifest bumps |
| `01ec4fc6d` | 18 code entries that lacked their `odoo-python` / `odoo-javascript` marker (found by the new T1 test) |
| `be8e25072` | Ledger SF101–SF107; PENDING "Ready" |
| (this commit) | this report; PENDING row moved to Released |

Six older country add-ons (cambodia, india, indonesia, malaysia, singapore, thailand): not touched.

## Per item

| # | Done | What changed | Left (why) |
|---|---|---|---|
| 1 | yes | Partial `.pot` modules (pb_budget, pb_pay, pb_approval_config, pb_form_studio, pb_form_studio_people, pb_settings). A full export per module (`odoo-bin i18n export`, scratch only) was compared with each `.po`. Entries still in the code but missing from the `.pot` were APPENDED to the `.pot` as the export writes them (old `.pot` text left byte-for-byte, SF57); entries no longer in the code were dropped. pb_pay's band-change condition words ("Bands changed", "Biggest move (%)", "People in those bands") moved to a module-level `FACT_WORDS` of `_lt` and are translated in `_approval_capabilities` (same pattern as pb_contracts, SF97; `_proposal_fact_specs` keeps its English). Missing words filled in the file's tone where the screens of W1 show them: pb_pay 37 (pay-review approval words and request field labels, reusing the wording other modules already use), pb_form_studio 12 (record form words), pb_budget 1, pb_statutory 7. pb_pay: translations and the `_lt` move only. | Words never written in Vietnamese at all (no hidden entry): pb_settings ~140 (company profile, outgoing email), pb_approval_config ~70, pb_form_studio_people ~60 (excluding technical artefacts). Not in this phase's scope — a writing job (SF105). |
| 2 | yes | Entries with no `#:` line (biz_approval_workflow, biz_access, pb_budget, pb_people_advanced, pb_close, pb_govt_reports, pb_statutory, pb_approval_config, pb_demo, pb_demo_seed, pb_hr_fullandfinal, pb_hr_payroll_vietnam, pb_lifecycle, pb_pay, pb_payruns, pb_tenants, pb_timesheet_approval). Each got the occurrence and marker a full export writes, or was dropped when its words are no longer called by that module's code. Most dropped entries were one batch of shared approval words copied into ~15 modules without occurrences (SF102): they could never be read, and a python `_()` is looked up in the CALLING module's `.po` anyway — no screen loses anything. 9 messages whose English had changed got their Vietnamese carried to the new wording (biz_approval_workflow 8, pb_payruns 1; SF103). 3 duplicate entries merged (SF104). pb_statutory's drawer "Yes"/"No" now follow the reader's language (they were literal English). pb_demo is not installed locally: done by reading its code (1 live entry, 17 dead). Then the new T1 test found 18 more code entries with no marker (SF107), fixed in `01ec4fc6d`. | — |
| 3 | yes | `--pbnh-teal` `#0F8B8D` → `#0C7273` (same hue, 181 degrees). Colour only: one custom-property value, no template, no rule. pb_joining's chips inside Add employee inherit it. The Pay Builder block inside Add employee uses the kit teal `#0F766E` (already ≥ 4.5) and the shell's `.pbgs-usual` is not used by Add employee: both unchanged. | — |
| 4 | yes | Cause: a screen opened on its own (menu, address, Command K) has no earlier crumb, so `HubBackChip` showed the `pb_back.label` stored in its ACTION RECORD context — plain English "Settings" (Group room, Approval Matrix) or "People" (Pay and the other People screens). Opened FROM the Settings page the chip names the previous crumb and was already "Quay lại Cài đặt". `pb_hub` `backWord()` maps those two stored words through `_t` (both already in pb_hub's Vietnamese). SF101. | A new English label written into an action record must be added to `backWord`. |

## Vietnamese entries that reach the screen, per module (read the way the server reads them)

| Module | Entries with Vietnamese before | Reach the screen before | Entries after | Reach the screen after |
|---|---|---|---|---|
| pb_pay | 936 | 915 | 955 | 955 |
| pb_budget | 326 | 299 | 303 | 303 |
| pb_approval_config | 932 | 909 | 909 | 909 |
| pb_form_studio | 491 | 488 | 500 | 500 |
| pb_form_studio_people | 146 | 135 | 135 | 135 |
| pb_settings | 894 | 885 | 885 | 885 |
| biz_access | 682 | 649 | 679 | 679 |
| biz_approval_workflow | 247 | 173 | 242 | 242 |
| pb_close | 133 | 111 | 111 | 111 |
| pb_govt_reports | 93 | 71 | 72 | 72 |
| pb_statutory | 207 | 185 | 193 | 193 |
| pb_people_advanced | 134 | 111 | 112 | 112 |
| pb_demo_seed | 34 | 18 | 18 | 18 |
| pb_demo | 126 | 108 | 109 | 109 |
| pb_hr_fullandfinal | 154 | 138 | 141 | 141 |
| pb_hr_payroll_vietnam | 643 | 626 | 627 | 627 |
| pb_lifecycle | 2039 | 2029 | 2029 | 2029 |
| pb_payruns | 781 | 780 | 781 | 781 |
| pb_tenants | 327 | 311 | 314 | 314 |
| pb_timesheet_approval | 50 | 49 | 50 | 50 |
| pb_hub | 93 | 93 | 93 | 93 |

"Reach the screen" = yielded by `PoFileReader` (the module's `.pot` merged in); the 18 marker fixes of SF107 are on top of these
counts (those entries were "readable" before but not loaded as code translations). Where "after" equals "before reach", the
unreadable entries were all words the module no longer uses.

## Tests

Local `~/odoo19`, both sides from the SAME layout (a full checkout each, copies of `sf_t2_base`): before = `8f7eb11e3` in a
separate git worktree, after = this branch. `-u` and `--test-tags` = the 20 touched modules with suites (pb_pay, pb_budget,
pb_settings, pb_new_hire, pb_statutory, pb_approval_config, pb_form_studio, pb_form_studio_people, biz_approval_workflow,
biz_access, pb_close, pb_govt_reports, pb_people_advanced, pb_demo_seed, pb_hr_fullandfinal, pb_hr_payroll_vietnam,
pb_lifecycle, pb_payruns, pb_tenants, pb_timesheet_approval).

| | Before | After |
|---|---|---|
| Tests run | 2104 | 2109 |
| Failed / errors | 21 / 2 | 25 / 2 |

Failing-name diff: the only new names were 4 subtests of my new `TestTidy3Vietnamese.test_t1_every_entry_readable`
(biz_access, pb_form_studio, pb_form_studio_people, pb_settings) — the marker trap SF107, fixed in `01ec4fc6d`; re-run of
`TestTidy3Vietnamese` after the fix: pass. No pre-existing name changed; pb_pay and pb_budget suites (T2): no new name.
pb_hub and pb_new_hire static tests run separately on both sides (pb_hub's change came after the big run): the same 4
failing names before and after (pb_hub palette gates ×2, "stacks nothing above twenty", pb_new_hire `test_s6…`), 45 → 50 tests.

| Test | Result |
|---|---|
| T1 every Vietnamese entry readable, no obsolete, code entries carry their marker, no "Odoo" in any msgstr, one repaired entry per module reaches the reader (python or browser catalogue), pb_pay band words and pb_statutory Yes/No in vi_VN (`pb_settings` `test_tidy3_vietnamese`) | pass |
| T1 every touched `.po` / `.pot` parses with polib (duplicates checked) and `PoFileReader` | pass |
| T2 pb_pay / pb_budget suites: no new failing name | pass |
| T3 markup: no `*.xml` in the diff of pb_new_hire, pb_workforce_setup, pb_leave_setup, pb_guided_studio; `test_tidy3_teal_text_reads_at_4_5` | pass |

## Walks (headless Chrome, no screenshots)

| # | Local (`sf_t3_walk`) | Server test copy (`claude_clone` from p0clone, 23:58–00:21 UTC) |
|---|---|---|
| W1 | Vietnamese reader (signed in again after the language switch, SF106) on Pay, Budget, Approval Matrix, Form builder, Access, Government reports, Insurance & Tax, Group room, Close: no English word that has Vietnamese in its module. Back chip: Pay "Quay lại Con người" (was "Quay lại People"), Approval Matrix / Group room opened on their own "Quay lại Cài đặt" (was "Quay lại Settings"), Group room from Settings "Quay lại Cài đặt", also after a page reload. English still seen is stored data or never written (SF105). | Same results. Insurance & Tax would not open for the walk user on the copy (no right to read tax tables — SF19/SF35, environment). |
| W2 | Add employee every step at 1440 and 700 px: teal words 3.56 → 4.95 ("Pay scheme", "Currency", "Usual", "Defaults from the team"), 4.12 → 5.72 ("Where most of your people work", "Straight away"). Below 4.5 only disabled buttons (opacity .45) and the dimmed phone mock (.78). Colour only, nothing moved. | Same: teal chip 4.95 at both widths; only disabled buttons below 4.5. |
| W3 | Console clean (only the known local `web_tour` 500 / worker noise, SF6). | Clean. |

## Release

**Released 9 December 2026, 11:55 am Sydney** (release `pbrel-20261209-004437-46094`, commit `be8e25072`, RESULT OK,
606 s down / 628 s total, 11:44–11:55 am; backups: last night's nightly, 5 h old). Command:
`WHO="Opus SETTINGSFLOW tidy3" tools/release.sh normal "<22 modules>" "<same>"`.

- **Rows carried (combined release rule):** only this phase's row — `docs/deploy/PENDING.md` on `origin/19.1` and
  `/opt/deploy-notes.md` showed no other ready row and no open START.
- Five upgrades EXIT 0, 0 errors (payobook 141 s, the others ~108 s); jobs 42 / 51 / 94 / 92 (and payobook) before = after.
- Versions installed: pb_pay 19.0.3.10.4, pb_budget 19.0.2.3.5, pb_settings 19.0.1.20.2, pb_new_hire 19.0.1.10.3,
  pb_statutory 19.0.1.5.5, pb_approval_config 19.0.1.10.8, pb_form_studio 19.0.1.8.2, pb_form_studio_people 19.0.1.9.1,
  biz_approval_workflow 19.0.1.9.2, biz_access 19.0.1.14.4, pb_close 19.0.1.3.2, pb_govt_reports 19.0.1.4.5,
  pb_people_advanced 19.0.1.2.2, pb_hr_fullandfinal 19.0.1.4.3, pb_hr_payroll_vietnam 19.0.1.2.7, pb_lifecycle 19.0.1.22.4,
  pb_payruns 19.0.3.6.4, pb_timesheet_approval 19.0.1.1.2, pb_hub 19.0.1.13.3 on all five databases; pb_demo_seed
  19.0.1.4.2 on payobook and rize; pb_demo 19.0.1.16.1 and pb_tenants 19.0.2.5.5 on payobook only (not installed elsewhere).
- The 22 module trees on the server are byte-identical with the commit; server log after the restart: 0 ERROR / CRITICAL.
- payobook.com, rize, sudima and p0clone sign-in pages answer 200; payobook.com's public Vietnamese word list serves pb_hub's
  "Settings" = "Cài đặt". Screens on payobook.com were not opened (nothing pressed).
- Row moved to Released in `docs/deploy/PENDING.md`.

## For the architect

- English left on the walked screens that translation files cannot fix (SF105): stored workflow / step / process names in the
  Approval Matrix ("No approval needed", "Their manager", "Other request", "Pay review"), country and statutory policy names,
  and screens whose Vietnamese was never written — Access Studio (biz_access) above all, pb_settings' company profile and
  outgoing email, parts of pb_approval_config, pb_form_studio_people, pb_tenants, pb_lifecycle. These are writing jobs.
- The Form builder's field list shows a few technical names ("name", "company_id", "employee_id", "notes") and "Account
  holder" in English for a Vietnamese reader; not traced in this phase.
