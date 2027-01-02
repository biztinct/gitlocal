# SETTINGSFLOW — fixes from the independent review: check report

Date: 8 December 2026 (Sydney). Checker: Opus (second builder; the first wrote the fixes and was paused before the checks).
Fix commit: `6c3c6187f` (already on `origin/19.1`, not released). This check changed no module code: every fix held.
Worktree: `gitlocal-worktrees/sf-fixes`, branch `settingsflow-fixes`, rebased on `origin/19.1` (no later commit touches the five modules).

Modules to release (versions already bumped by the fix commit):
`pb_settings 19.0.1.19.1`, `pb_guided_studio 19.0.1.9.1`, `pb_org_structure 19.0.1.1.1`, `pb_leave_setup 19.0.1.3.4`, `pb_pay 19.0.3.10.2`.

Release state: **not released — waiting for release hours.** The check finished at 1:40 pm Sydney on a Tuesday (window Mon–Fri 01:00–12:59).
Next window: `WHO="Opus SETTINGSFLOW review fixes" tools/release.sh normal "pb_settings,pb_guided_studio,pb_org_structure,pb_leave_setup,pb_pay" "pb_settings,pb_guided_studio,pb_org_structure,pb_leave_setup,pb_pay"`.
Note for whoever releases: the P8c builder is also changing `pb_settings`; if P8c lands first, its version wins and these fixes ride along (they are on 19.1 already).

## The fourteen findings

| # | What was wrong | What changed (6c3c6187f) | Test | Verdict |
|---|---|---|---|---|
| 1 | `pb.settings.claims_pay` had no read gate: any signed-in user (portal too) got the company's total of approved claims waiting for the pay run and who last changed the setting. | `Setup.check_access('create')` on `pb.expense.pay.setup` before anything is worked out (the pop-up's own access list: internal users only). | `test_f1` — portal user gets AccessError and `default_get` is never called; an internal user still reads it read-only. | Fixed. No widening: the check uses the caller's own rights. |
| 2 | Kinds of leave: Undo of a Pay change re-derived "who pays" from the changed row, so external/mixed came back as employer and the paid share was lost. | `listSave` keeps `was` (row before the change) and hands it to the adapter; leave Undo sends `pay`, `funding`, `pay_pct`, `employer_pct` from it. The list row (`_row`) now carries both shares; `get_kind` already did. | `test_f2` — paid/external, paid/mixed 40%, partial 60%: change then Undo restores all four values. Walk below. | Fixed. |
| 3 | A new journey checklist was created switched on (sequence 10, onboarding) and, once its "For" was set, replaced the shipped checklist for new journeys while still empty. | Created with `active: false`; the add line says "switched off… then switch it on". The list reads with `active_test: false`, so the row shows with its switch off. | `test_f3` — the adapter sends `active: false`; `pick_for` does not pick a switched-off checklist. | Fixed. Switching an empty checklist ON is a deliberate act and still makes it the one used (unchanged design). |
| 4 | Several screen labels stayed English for Vietnamese readers (po entries lacked `odoo-javascript`); the On column header could read "Lúc"/"Vào ngày". | `#. odoo-javascript` + static occurrence on the entries in both `pb_settings.pot` and `vi_VN.po`. | `test_f4` — every `_t`/`translate` string of the in-place Settings files is in the vi_VN browser catalogue. Walk: "Tên sản phẩm", "Đăng nhập bằng Zoho", "Bật" seen on screen. | Fixed. Checked all seven named words carry the flag in BOTH files (ledger SF83). |
| 5 | Approval kind label "Archive or bring back a band" had no translation path. | `_lt` label in `KIND_WORDS`; `_proposal_kind_label` and `_approval_capabilities` overridden to translate it; pot + vi_VN entries. Every place the label is shown goes through `_proposal_kind_label` (checked in `biz_approval_workflow/models/proposal.py`). | `test_band_active_kind_label_has_a_translation_path`. | Fixed. Older kind labels of other modules have the same gap (out of scope, not new). |
| 6 | The page's own save checks also ran on the full native Zoho/Branding form: clearing the Zoho client secret there silently did nothing but reported success. | `pb_save_section(..., in_place=False)`; checks run only with `in_place=True`, which only `settings_studio.js` sends. | `test_f6` + updated `test_settings_inplace` — the native form clears the secret as before; the page's empty box keeps it; colour check only on the page. | Fixed. The native form saves exactly as before P6 (still admin-only behind `_pb_section_guard`), so no new rights hole. |
| 7 | A typo in a number box ("5.500.000", "40,5") was saved as 0. | Number cells and number fields are text boxes (`inputmode="decimal"`) read by one strict parser `gsParseNumber`; anything else is refused with "Type a number, %s or more." and the saved value stays. GsField also refuses below `min`. | `test_34` (pb_guided_studio). Walk below. | Fixed. Only the Settings page uses these shell parts (checked: no other screen draws GsField / GsListEditor / GsRowPanel), so Add employee, Leave policies and Workforce setup are untouched. The field's `max` was only ever a browser hint; the server still checks it. |
| 8 | Same as 2 (Undo of leave Pay loses funding). | As 2. | As 2. | Fixed (duplicate of 2). |
| 9 | "Show more" after Add skipped one server row and never went away. | Next page offset counts only rows read from the server (`addedIds`); an empty page ends the list. | `test_f9`. Walk below. | Fixed. |
| 10 | Escape in the row side panel closed the panel even while editing a box. | Escape inside a box/textarea/select belongs to the box; focus moves to the panel title; the next Escape closes the panel. | `test_34`. Walk below. | Fixed. |
| 11 | Loading-screen logo preview kept the old picture after a replacement (same address). | `loaderPreview` adds `?unique=<time>` after a successful upload. | `test_f11`. Walk below. | Fixed. |
| 12 | Archiving a job from Job structure archived every candidate application of that job; Undo did not bring them back. | `set_job_active` reads the job's active candidates first and puts exactly those back after the write; already-archived ones stay archived. Nothing in the applicant write chain reacts to `active` (checked hr_recruitment and every pb override). | `test_t8c` — 3 live + 1 refused: archive and Undo leave them exactly as they were. Walk below (local and server copy). | Fixed. |
| 13 | The archive check counted leavers (archived employees), refusing a job the list shows with 0 people. | Holders counted with `active_test=True` on employees, matching the People column. | `test_t8d`. | Fixed. |
| 14 | Duplicate-name check used `=ilike` unescaped: "Sales_Lead" clashed with "Sales Lead". | `escape_psql(name)`. | `test_t8e`. Walk on the server copy: "Sales Lead" and "Sales_Lead" both added. | Fixed. |

## Tests (local, `~/odoo19`, copies of `sf_base`)

Command per side: `-i pb_org_structure -u pb_guided_studio,pb_leave_setup,pb_org_structure,pb_pay,pb_settings --test-tags /pb_guided_studio,/pb_leave_setup,/pb_org_structure,/pb_pay,/pb_settings`.

| | Before (`6c3c6187f^`) | After (19.1 tip) |
|---|---|---|
| Tests run | 428 | 440 |
| Failed | 4 | 4 |
| Failing names | `TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install`, `TestT3bLetterToken.test_t3b_9_letter_redirect_carries_the_token`, `TestVietnameseIsComplete.test_t4c_…` (46 English terms both sides) | the same four |

No new failing name. The twelve new tests (f1, f2, f3, f4, f6, f9, f11, t8c, t8d, t8e, test_34, band label) all pass.
`.po`/`.pot` of the five modules parse with `PoFileReader` (37 / 668 / 305 / 1327 / 1050 entries).

## Browser walks (local, `sf_fix_after`, headless shell + CDP; the DevTools browser was held by another session, SF28)

- Job structure, 61 jobs: first page 50, Add "Zzz RF walk keeper", Show more → 61 rows, 61 distinct, none missing against the server, button gone.
- Job archive + Undo: job with 3 live candidates and 1 refused. Confirm reads "It leaves this list and every picker. Nothing that names it changes." After Archive: job off, candidates `true,true,true,false`. After Undo: job back, candidates `true,true,true,false`.
- Kinds of leave Pay Undo: paid/external → Unpaid (unpaid/none) → Undo → paid/external. Partly paid 60% mixed 40% → Paid (paid 100% mixed 40%) → Undo → partial 60% mixed 40%.
- Number typo in "Days a year": "1.000.000", "40,5", "12abc" each refused with "Type a number, 0 or more.", value stays 12; "12.5" saved.
- Journey checklists steps panel: Escape while renaming a step → rename put back, panel stays, focus on the title; Escape again → panel closes.
- Branding: two loading-screen logo uploads → same picture address with a new `unique` mark each time.
- Vietnamese reader: "Tên sản phẩm", "Đăng nhập bằng Zoho", Kinds of leave headers "Loại nghỉ | Số ngày mỗi năm | Lương | Bật".
- Console: only copy artefacts (tour asset and worker script 500 — no filestore in a `createdb -T` copy, SF86).
- Not walked: a number typo in a Settings field (the Overtime ceilings step showed facts + Open for this user); covered by `test_34` and the shared parser walked above.

No screenshots were taken.

## Server test copy (`ops/claude_clone.sh`, Payobook19v2)

- `up` from p0clone at commit `9e75b3f49` (19.1 tip, includes the fixes), upgrade of the five modules: 0 ERROR/CRITICAL lines; versions in the copy match the manifests above.
- Look-through as the walk user: Job structure, Journey checklists (panel Escape twice: stays, then closes), Kinds of leave (4 columns), Branding (logo field). Added "RF clone Sales Lead" and "RF clone Sales_Lead" (no false clash), archived one and Undo brought it back.
- Copy's log: one `FileNotFoundError` for a picture missing from the linked filestore (copy artefact).
- Dropped. deploy-notes: START/DONE pairs for `up` (02:29/02:33 UTC) and `drop` (02:39 UTC).

## Observations outside the fourteen (not changed)

- Workforce › Settings in Vietnamese still shows "Attendance connectors" and the main Settings rail shows "Workflow Studio" in English (step titles, not in this review's list).
- Other modules' approval kind labels (`pb_close`, `pb_contracts`, `pb_govt_reports`, …) are plain strings like finding 5 was.
