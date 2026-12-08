# SETTINGSFLOW TIDY 2 — Contracts/Group Vietnamese, screen grey text, Learn studio name (report)

Builder: Opus, 9 December 2026 (Sydney), one session. Spec: `SETTINGSFLOW_TIDY2_HANDOVER.md`.
Worktree `gitlocal-worktrees/settingsflow`, branch `settingsflow`, rebased on `origin/19.1` (`a5bb62acd`), pushed to `19.1`.

## Commits

| Commit | What |
|---|---|
| `2d91d520b` | PENDING row "In preparation" |
| `54fc87f19` | Item 1: full `.pot` for pb_contracts and pb_group, vi_VN.po rebuilt against it, dynamic labels marked `_lt`, T1/T2 tests |
| `54f7bb07f` | Item 2: Workforce set-up and Add employee grey tokens → quiet grey, contrast tests |
| `fb9436ced` | Item 3: Learn practice Settings says "Xưởng quy trình" (practice-data.js + regenerated fixture.js) |
| `1060eac85` | T1 fix: the `odoo-python` / `odoo-javascript` marker is an extracted comment (`#.`), not a `#,` flag |
| `17dd02ff3` | Extraction artefacts out of the `.pot` (`key`, and the new tests' own subscripts) — found by pb_group's "every exported term has Vietnamese" test |
| `1da49a69f` | PENDING "Ready" |
| `dbd45cfc8` | Ledger SF97–SF100 (released commit) |
| (this commit) | this report; PENDING rows moved to Released |

Versions: pb_contracts 19.0.1.17.4, pb_group 19.0.2.1.5, pb_workforce_setup 19.0.1.9.2, pb_new_hire 19.0.1.10.2, pb_learn 19.0.20.13.37.

## Per item

| # | Done | What changed | Left (why) |
|---|---|---|---|
| 1 | yes | Choice: **rebuild** the `.pot` (not delete it) — a full export was possible from a local database with both modules installed (`odoo-bin i18n export`), and keeping a `.pot` keeps the occurrences/flags authoritative. `vi_VN.po` rebuilt against it: existing Vietnamese kept, occurrences and `#. odoo-python/odoo-javascript` taken from the `.pot`, 30 (pb_contracts) + 23 (pb_group) new entries in the file's tone (mostly the approval-request field labels: "Tiêu đề", "Lý do không thực hiện được", "Thử lại", …), dead entries for strings no longer in the code dropped (20 + 22: the old board's words, old role names). Words looked up at run time (`_(self._TERM_WORDS[key])`, `_(label)`, fact-spec labels) were invisible to the export, so they are now module-level `_lt` dicts (pb_contracts `TERM_WORDS`/`FACT_WORDS`, pb_group `POLICY_WORDS`/`FACT_WORDS`) and the Approval Matrix condition words are translated in `_approval_capabilities` (SF97). English unchanged. **Count (SF90 one-liner): pb_contracts 11 → 359 readable Vietnamese entries (of 360 in the `.pot`; the one without Vietnamese is the `state` artefact of older code); pb_group 336 → 381 of 381.** | `state` in pb_contracts' `.pot` is an extraction artefact of older code (`'requires': ['state', …]` inside a `_()` call), left untranslated (never shown); the `key` artefact the tidy's kind-label code made is gone (`_words()` helper). id_ID.po of pb_contracts: its 3 entries are all still readable. |
| 2 | yes | `--pbws-muted`, `--pbws-faint`, `--pbnh-muted`, `--pbnh-faint` now resolve to a quiet grey built like the shell's `--pbgs-quiet` (kit muted mixed 15% toward the ink), in a tail block of custom properties only — colour only, no markup, templates untouched. Built from `--pbim-muted` / `--pbim-text`, not from itself (SF99). | Not grey, so not changed (owner said grey labels): Add employee's teal labels and chips ("Pay scheme", "Currency", "Usual", "Defaults from the team" 3.56 on teal-soft; "Where most of your people work", "Straight away" 4.12 on white). The "nobody to invite" phone mock is drawn at opacity .78 on purpose, so its two grey lines read 3.41 (was 1.96/2.97). Disabled buttons (opacity .45) are exempt. |
| 3 | yes | `docs/tutorial_poc/author/practice-data.js` `B("Workflow Studio", "Xưởng quy trình")`; `pb_learn/static/src/engine/fixture.js` regenerated with `gen_learn_data.py` (a one-line diff — the file is generated, the handover's "practice-data.js" is its source). | — |

## Other modules with the partial-`.pot` problem (not fixed — not trivial: each needs a re-export, a check of its dynamic labels and its own release; ledger SF100)

| Module | Vietnamese entries not in its `.pot` | Of those, still used in the code |
|---|---|---|
| pb_budget | 27 | 3 ("Budget upload · %(n)s line(s)", "Expense · %(what)s", "Added.") |
| pb_pay | 21 | 3 (bands fact labels "Bands changed", "Biggest move (%)", "People in those bands" — a dynamic-label case too) |
| pb_approval_config | 23 | 0 |
| pb_form_studio_people | 11 | 1 ("Standard fields") |
| pb_settings | 9 | 1 ("Open") |
| pb_form_studio | 3 | 0 |

Two related traps found by the same count (also SF100): entries with no `#:` occurrence line are never read (biz_approval_workflow 74, biz_access 33, pb_budget 23, pb_people_advanced 23, pb_close / pb_govt_reports / pb_statutory 22 each, ten more with 1–18); the six old country modules (Cambodia, India, Indonesia, Malaysia, Singapore, Thailand) use pre-Odoo-12 occurrence lines, so only 5–7 of their 25–29 entries are read.

## Tests

Local (`~/odoo19`, copies of `sf_t2_base` = `sf_p8c_base` upgraded to `origin/19.1`). Command per side: `-u pb_contracts,pb_group,pb_workforce_setup,pb_new_hire,pb_learn --test-tags /pb_contracts,/pb_group,/pb_workforce_setup,/pb_new_hire,/pb_learn,/pb_guided_studio,/pb_leave_setup`; before = these five modules from `9ad0516ec` in an addons folder ahead of the worktree, after = this branch.

| | Before | After |
|---|---|---|
| Tests run | 909 | 915 |
| Failed / errors | 22 / 14 (35 names) | 26 / 3 (27 names) |

New failing names in the after-run: 4, none left.
- `pb_contracts` / `pb_group` `TestTidy2Vietnamese.test_t1_every_entry_readable` (my new tests): they looked for the `odoo-python` marker in `#,` flags; it is an extracted comment. Fixed (`1060eac85`).
- `pb_group` `TestP7Vietnamese.test_t4…` and `test_t4c…`: the full export carried `key`, an artefact of `self.env._(KIND_WORDS[row['key']])`, with no Vietnamese. Fixed at the source (`17dd02ff3`). Re-run of `/pb_contracts,/pb_group` after both fixes: 113 tests, 1 failure, the pre-existing `TestCd1Contract360.test_01_payload_carries_every_top_level_key`.
- `pb_learn` `TestLearnrevP4.test_d5_the_lesson_panel_runs_in_node` ("a field step shows the field's real readers (Used by) as chips"): run directly with node it fails the same way on the `9ad0516ec` copy of pb_learn — not caused by this change (my pb_learn change is one label).

Names that disappeared (12, e.g. `TestNewHireStatic.test_s2_every_icon_exists`, `TestSetupStatic.test_s2…`, `TestGroupStaticContract.test_t12…`, `TestP5aDependants.test_t7…`) are artefacts of the before side: its five modules sat in a separate folder, so file checks that look at neighbouring modules (the shared icon registry, other modules' files) failed there. Not claimed as fixes.

| Test | Result |
|---|---|
| T1 `pb_contracts` / `pb_group` `test_tidy2_vietnamese`: every Vietnamese entry readable by `PoFileReader`, in the `.pot`, with its `odoo-python` / `odoo-javascript` marker; 5 samples per module reach the reader in vi_VN (python `_lt` word, Approval Matrix condition word, two browser words, a stored field label) | pass |
| T2 every touched `.po` / `.pot` parses (polib and `PoFileReader`); no "Odoo" in any msgstr (in T1, and a grep of both files) | pass |
| T3 markup unchanged: no template (`*.xml`) of pb_workforce_setup, pb_new_hire, pb_leave_setup or pb_guided_studio is in the diff; the new `test_tidy2_grey_text_reads_at_4_5` in both screens checks the tail block holds custom properties only and the quiet grey is ≥ 4.5 on nine backgrounds | pass |


## Walks

Local `sf_t2_walk` (copy of `sf_tidy_walk`, upgraded to this branch; walk user `platform.recovery`, run-time password deleted), headless Chrome (Playwright), no screenshots. Server copy: `ops/claude_clone.sh up` 22:33–22:38 UTC (upgrade 0 ERROR), walk user given a run-time password over stdin plus the attendance / HR / Time Off / group roles on the copy only, the copy's service restarted once so the new role applied, `drop` 22:50 UTC; every START has its DONE.

| # | Local | Server copy (`claude_clone`, from p0clone) |
|---|---|---|
| W1 | Vietnamese reader: Contracts board, a contract panel (Ananya Rao), Group room — 0 words left in English that have Vietnamese in the module (every text node and placeholder/title/aria-label compared with the `.po`). | Same on the copy (board, panel of Linh Tran, Group room): 0. |
| W2 | Every step of both screens, 1440 and 700 px, colour of each text against its real background, parsing `rgb()` and `color(srgb …)` (SF96), waiting for animations, opacity reported separately (SF98). Workforce set-up: 33 grey kinds below 4.5 → 0 (faint 2.23–2.64 → 4.89–5.79; table heads 2.54 → 5.56; day initials 2.47 → 5.41; chips / segmented 4.18 → 5.08; the question's lead 4.41 → 5.36; launch lines 4.02 → 4.89; lowest grey after 4.69). Add employee: every grey kind ≥ 4.65 except the dimmed phone mock (above); "Payroll-ready" label 2.64 → 5.79, "optional" / "Not set" 2.64 → 5.79, segmented 2.32 → 5.08, the selected way's line 4.02 → 4.89, the question 4.41 → 5.36. Leave policies: unchanged (same list as before; it does not use these tokens). Nothing moved: the change is custom-property values only. | Workforce set-up 108 / 104 text kinds, Add employee 54 / 49: lowest grey 4.76 (1440) / 4.89 (700); left below 4.5 only the disabled buttons and the teal chip. |
| W3 | Learn practice Settings drawn in Vietnamese: the Workflow Studio row reads "Cài đặt › Phê duyệt › Xưởng quy trình"; "Workflow Studio" nowhere in it. | Same. |
| W4 | Console: 0 errors / warnings on every walk. | 0. |

## Release

**Released 9 December 2026, 10:25 am Sydney** (release `pbrel-20261208-231608-2697`, commit `dbd45cfc8`, RESULT OK, 510 s down /
530 s total; backups: last night's nightly, 3 h old). Command:
`WHO="Opus SETTINGSFLOW tidy2" tools/release.sh normal "pb_contracts,pb_group,pb_workforce_setup,pb_new_hire,pb_learn,pb_settings" "<same>"`.

- **Rows carried (combined release rule):** this phase's row, and "Settings: the small step icons no longer show on top of the opened main
  menu" (pb_settings 19.0.1.20.1, commit `fb2e6e04f`, the architect's fix, added on the coordinator's instruction). No other row was pending.
  Two later commits on 19.1 (`bf1c2b18a`, `a5bb62acd`) change AGENTS.md and the design standard only — no module.
- Five upgrades EXIT 0, 0 errors (payobook 115 s, the others ~90 s); jobs 64 / 42 / 51 / 94 / 92 before = after.
- Every version installed on every database: pb_contracts 19.0.1.17.4, pb_group 19.0.2.1.5, pb_workforce_setup 19.0.1.9.2,
  pb_new_hire 19.0.1.10.2, pb_learn 19.0.20.13.37, pb_settings 19.0.1.20.1 × payobook, payobook_template, p0clone, rize, sudima (30 checks).
- The six module trees on the server are byte-identical with the commit; server log after the restart: 0 ERROR / CRITICAL lines.
- payobook.com, rize, sudima and p0clone sign-in pages answer 200. payobook.com's public Vietnamese word list now serves 181 Contracts words
  ("Thử lại", "Sắp kết thúc") and the Group room's ("Đã gửi phê duyệt."). Screens on payobook.com were not opened (no login there; nothing pressed).
- Both rows moved to Released in `docs/deploy/PENDING.md`.


## New gotchas (ledger)

SF97 a full `.pot` only holds what the extractor sees — dynamic `_()` lookups lose their Vietnamese; mark them `_lt`. SF98 contrast walks must handle ancestor opacity and running animations. SF99 a token overridden with a mix of itself is a CSS cycle. SF100 the other modules with Vietnamese that never reaches a screen.
