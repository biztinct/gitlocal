# Batch 1 · Pay help videos

All ten requested guides have scripts, practice data, search terms, access checks and a **Show me how** button. The practice run saved all four snapshots after two passes each. After Run 3, nine guides passed in both languages. Only Load pay data needs another recording in English and Vietnamese. The public catalogue keeps the original 30 entries unchanged. The new entries have no duration or tracks and stay hidden until the checks pass.

Each case has three chapters, a wide 1280 × 720 picture in English and Vietnamese, and English, Vietnamese and Indonesian speech and captions. Indonesian defaults to the English picture. The recorder checks the screen language, overlays, branding and highlights at 35% and 85% of each caption. Existing notices remain visible. The export rejects a failed, incomplete or unchecked case, a missing translation, a voice overrun, a blocked word, a duration outside 60–120 seconds or a chapter count outside 3–6.

## Paths and expected results

Start in **Payroll** on each row. All examples use invented people in DEMO Sunrise Trading. The paths come from the hub and the Awards and Loans menu extensions. The last column gives the Learn lesson key and the extra permission for that task. The Payroll menu and section must also be available to an internal user. The library, search and direct media route check access again. A recording grants no authority to change pay.

| Guide | Where to go and why | Learn and access |
| --- | --- | --- |
| Load pay data | **Inputs → Load pay data** has the guided file check. Pick **Sunrise monthly pay and bonuses** or **Lương tháng và thưởng Sunrise** and this month. Load the in-memory CSV. Match Lan, Mai and Minh, validate and submit. Check the same three rows are with Bao and no new payslip or employee exists. | `import` · read the scheme and create, read and edit import batches and lines |
| Check a payslip | **Payslips → Lan Nguyen** has the nine lines together. Add salary and allowances once. From 19,030,000 VND subtract insurance and tax of 2,311,500 VND to get 16,718,500 VND. Check each displayed amount. | `payslips` · read runs, payslips and lines |
| Compare with last month | **Results → Open results → Compare payslips → Export to Excel** shows each person's last earlier payslip on the same scheme. Minh's basic pay rose from 17,500,000 to 18,000,000 VND. Check the 500,000 VND change and compare the downloaded workbook with the returned bytes. Excel has the current figures. Differences appear on screen. | `afterrun` · use the Results service's formula staff check |
| Send and approve | **Runs → calculated draft → Submit for approval → Open the approval → Inbox → Approve** covers the handover. Hoa verifies 50,155,500 VND and submits. Switch privately to Bao, check the same request, approve and verify the finished run and three finished slips. This starts after calculation and shows the decision. | `payruns`, `approvals` · read and edit runs with the inbox installed. Only the assigned reviewer decides. |
| Download the bank file | **Pay out → approved run → Money out → Bank file** shows exclusions, layout and total before download. Prepare the Vietcombank file for three payments totalling 50,155,500 VND. Check its filename, length and saved status. Delete the temporary download. No release or bank upload. | `afterrun` · delivery and money permissions, run read and bank file read/create |
| Check final pay | **Settle → An Bui** opens the settlement breakdown. Check the period, basic pay, allowances, leave and tax. The example pays 9,000,000 + 300,000 − 100,000 = 9,200,000 VND. Read it again without changing it. | `fullfinal` · feature on and settlement read access |
| Hold pay | **Payslips → Minh Tran → Hold pay** has the reason and the release control. Check that only Minh is held, the reason and officer match, and his net pay is unchanged. Payment and payslip email wait. Leave the hold in place. | `payslips` · payslip read access plus hold support and the money role |
| Back pay and part months | **Adjust → Retro → Minh Tran**, then **Proration → Mai Le**. Compare Minh's old and corrected pay. For Mai, divide 18,000,000 VND by days in the month, multiply by days after the first ten and round to whole dong. Check both saved details. These are draft calculations. | `adjust` · `retro_proration` on and read access to both records |
| Pay a bonus | **Awards → New award → Send for approval → Put awards into a pay run** is the one-off payment flow. Enter 500,000 VND for Lan, review the single person and confirm. Check the award is queued once, basic pay stays at 18,000,000 VND and net rises to 17,218,500 VND. Payment follows the run. | `afterrun` · Awards menu group, write and approval rights, pay feed available |
| Give a loan | **Loans → New loan → Send for approval** offers both a loan and an advance. Choose a loan, check the leaving rule and compare the saved schedule with the preview. Three repayments of 1,000,000 VND start next month. Recording the 3,000,000 VND balance moves no money. | No dedicated lesson found. Payroll officer or manager with loan read and create access. |

The new entries use the Back office group. Runs, Payslips and Pay out can each offer two guides. Permissions and available pictures decide which ones appear. The shared location bar holds the new buttons. Runs keeps its existing header. Pay out keeps the old sending shortcut when only that guide is available. The common component uses the round icon and title at 1000 px and below.

## Run 1 fixes

The original seed tried to change the live monthly scheme when adding a bonus to gross pay and subtracting loan repayments from take-home pay. The product refused the first formula change before either language saved a snapshot.

- The main copy now starts with a separate draft. It checks the usual pay, a 500,000 VND bonus and a 1,000,000 VND repayment before activation. Hoa proposes the scheme. An Vo, Bao Do and Vy Ho decide in order through the existing scheme route. The seed checks the original scheme is unchanged and reuses the approved copy on the second pass.
- Hoa requests the three staff assignments through the scheme board. Bao approves the move on the standard route. The seed checks the assignment, the draft run and all three draft slips before recording. The upload case selects the new scheme by name.
- Results and Adjust use Minh's separate previous-month draft, calculated from 17,500,000 VND. The seed leaves Lan's finished phone history alone. The three current payslips still total 50,155,500 VND.
- The bank copy keeps the original scheme. Hoa submits the run and Bao approves it through the approval engine. The seed checks the finished slips, the approval and the amount available for the file. The second pass skips submission and the decision. No money is released.
- The two language commands and snapshot names are unchanged. The first run supplied a failure trace only. The fixes were checked offline.

## Run 2 fixes

Reuse the four saved snapshots. All three cases use **main**. No seed, product or permission change is needed for these fixes. The seven guides that passed in both languages are unchanged.

- **Load pay data, both languages.** The case read two empty fields as soon as the mouse button came up. Both pictures show the right December dates after the screen finished updating. The script selects the translated current month, waits for both exact dates together and checks both dates on the upload. It scrolls to the footer after the file name appears.
- **Send a run for approval, Vietnamese.** Longer lines moved Bao's name below the visible area. The case lets the refreshed card settle, then centers the route before outlining the name. It also centers the button when Bao opens the same run. Both outline checks and the separate reviewer remain required.
- **Give a loan, English.** The English recording took 122.739 seconds, against 78.901 seconds in Vietnamese. The three chapters added 19.488, 17.287 and 7.063 seconds respectively. All 12 outlines and the saved schedule passed. There was no voice overrun. The failed recording saved chapter times only, so the exact source of the extra time is unknown. The recorder was generating three voice tracks while preparing each shot. The loan now prepares eight fixed lines before the clock starts. Two button labels still come from the real screen. Showing amount with first month and leaving rule with reason removes two rounds of screen setup while keeping all 12 targets, the preview and the saved loan check. The 60–120 second rule is unchanged. For this case each step in the private `run.json` now records the gap before the step, voice preparation, screen preparation and display time in milliseconds. Voice and screen preparation overlap.
- **Loan notice.** The final picture includes a notice about a missing repayment item. The board checks all active schemes in the company when any loan is open. The notice does not say which scheme Lan uses. The case checks the recorded debt and schedule. It makes no payment or deduction.

## Run 3 · Payroll import permissions

**Verdict (a).** A payroll worker who already has permission to create imports can load a pay file without an Accounting role. The basic Payroll Officer title alone does not grant every import permission. Hoa already has the necessary permission through Formula Manager. Her roles and all four snapshots stay as they are. Approval passed in 76 and 72 seconds, and the loan passed in 66 seconds in both languages. Leave all nine passing guides alone.

**How customer roles work**

- `pb_vendor_access/hooks.py` describes bringing in pay data as part of the Payroll officer job. Its `ROLE_ABILITY_GROUPS` maps payroll officer and manager to the base payroll groups. `NEW_ABILITIES` maps payroll desk work and management to the core payroll groups and `formula-build` to Formula Manager. The Pay formula builder role can be assigned separately.
- `biz_access/models/pb_role_profile.py` computes each profile’s groups from its selected abilities. In `biz_access/models/role_assignments.py`, `_groups`, `_pb_desired_groups` and `_pb_reconcile_access` combine active assignments with existing access. There is no automatic Accounting grant for these abilities.
- The group links in `pb_hr_payroll_base/security/payroll_base_security_enhanced.xml` go from Manager to Officer to Base User. In `om_hr_payroll/security/hr_payroll_security.xml`, Payroll Manager includes Payroll Officer, which includes HR User and Contract Manager. In `pb_hr_payroll_formula/security/formula_security.xml`, Formula Manager includes Formula User, which includes Payroll Officer. None of these `implied_ids` grants journal access. The import batch and line entries in `pb_hr_payroll_formula/security/ir.model.access.csv` give Formula Manager create and edit rights. Both run reports confirm that Hoa lacks journal access.

**Failure and fix**

The supplied `B1_RUN3_load_pay_data.txt` was empty here. Both saved run reports show the journal refusal at step 7. In `pb_import_wizard/models/pb_import_wizard.py`, `create_and_load` creates the batch before parsing the file. With neither a batch nor a scheme journal selected, `HrPayrollImportBatch.create` looked up the first general journal as the uploader. That search required a separate Accounting permission.

Only the default lookup during batch creation can now use elevated access. It first checks the caller can create imports and the company is in the caller’s enabled companies. It searches for one active general journal in that exact company, in the same sequence and ID order, then returns the ID in the caller’s original access context. Existing journal readers keep their record restrictions. The form lookup, batch and scheme choices, file processing, approvals, payslips, journal creation and all writes are unchanged. The wizard returns no journal details.

An offline check ran the original and revised methods against simulated access rules. It reproduced the original refusal and checked the corrected lookup, company boundary, creation permission, ordinary reader and form access, priority of saved choices and missing journal. The five database tests in `TestImportJournal` still need the private practice environment with the guided import module installed. They include a real CSV upload as a payroll manager without Accounting. No database or recorder ran here.

**Retry only Inputs.** Restart the private practice app with the revised Python code using `sh tools/help-video/seed/b1.sh serve` from the worktree root. No seed or snapshot command is needed. In terminal two, with the same setup as below, run

```sh
node run.js office.load-pay-data --lang all
```

## Practice copies

The two states are independent. Each starts from today's original office snapshot, with the original file store. The seed accepts only `hv_demo` on port 5544. It disables outgoing mail servers, checks the practice company and rejects unexpected staff or dates. The launcher binds to loopback and disables scheduled jobs. Keep external email and bank connections disconnected.

- **main** serves nine cases. It keeps the calculated draft, gives Hoa payroll manager, formula manager and compensation head rights within Sunrise, and gives Bao and Vy formula manager rights for the assignment and activation decisions. An Vo gets formula read access. One independent decision replaces three only for this practice pay run. The pay file still goes through its own checks. The bonus and loan use the practice company's automatic approval choice. Award letter email and finance packs are off. The two ledgers are enabled here. An is separate from the three people in the run.
- **bank** serves only the bank download. It uses the approved run, invented account details and automatic bank file approval. It starts without a bank file. Hoa gets the payroll manager role and Bao gets formula read access. No payment is released.

## Seed, snapshot and record

Use the worktree root in each terminal. Start with the practice app stopped, private database engine on 127.0.0.1 port 5544, today's verified `hv_office_seeded` and `hv_office_seeded_vi`, matching file store, current practice modules and PDF maker. See the [seed guide](../../../tools/help-video/seed/README.md) to rebuild the originals. Use the same Vietnam date throughout. Set `HV_PASSWORD` privately in terminal one to match the ignored practice account map. Bao uses the same practice password as Hoa.

### Terminal one

```sh
sh tools/help-video/seed/b1.sh en &&
sh tools/help-video/seed/b1.sh vi &&
sh tools/help-video/seed/b1.sh serve
```

Each language command restores the original once per state, runs the seed twice, compares the complete `HV SEED OK` lines including IDs and only then saves each snapshot. Expect four saved names, `hv_b1_main`, `hv_b1_bank`, `hv_b1_main_vi` and `hv_b1_bank_vi`. The originals and N4 snapshots are untouched. For a single retry with the app stopped, add `main` or `bank` after the language, for example `sh tools/help-video/seed/b1.sh vi bank`. Restart with the same serve command.

### Terminal two

Use the sibling worktree's existing packages and private account map. Each command restores the right snapshot separately for English and Vietnamese. It records all three voices by default. Stop on the first failure.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
test -f accounts.local.json || ln -s "$NODE_PATH/../accounts.local.json" accounts.local.json
export HV_BASE=http://127.0.0.1:8169
node run.js office.load-pay-data --lang all &&
node run.js office.check-a-payslip --lang all &&
node run.js office.compare-with-last-month --lang all &&
node run.js office.send-run-for-approval --lang all &&
node run.js office.download-the-bank-file --lang all &&
node run.js office.check-final-pay --lang all &&
node run.js office.hold-someones-pay --lang all &&
node run.js office.back-pay-and-part-months --lang all &&
node run.js office.pay-a-bonus --lang all &&
node run.js office.give-a-loan --lang all
```

After all 20 recordings pass and the pictures, captions and audio have been reviewed, use a fresh private folder outside the repository. From the same terminal run

```sh
node catalog.js &&
node export-catalog.js --b1-only &&
sh export-media.sh --b1-only "$HOME/help-video-b1-media"
```

Expect 60 voiced videos and 60 caption files. This targeted export preserves the other 30 rows, including any newer N4 recording details present in the combined catalogue. For metadata alone I used `node tools/help-video/export-catalog.js --prepare-b1` from the root.

## Product changes and remaining screen details

| Module | Version | Change |
| --- | --- | --- |
| `pb_help_videos` | 19.0.1.4.0 | Adds ten guides, screen hints, matching, Learn links and access checks. |
| `pb_hr_payroll_formula` | 19.0.1.176.6 | Look up the default journal for an authorised payroll import without granting Accounting access. |
| `pb_import_wizard` | 19.0.1.4.3 | The progress notice now says **Saving pay data…** while the file is submitted. It previously said payslips were being created before approval. A failed submission stays on the check screen and shows the error. |
| `pb_comp_ben` | 19.0.1.8.4 | The Awards date could fall one month early east of UTC. The picker could show other companies' runs. The suggested date now starts next month. The picker, preview and confirmation use the active companies and reject a run containing outside slips. A refreshed, automatically approved award now shows **Approved** instead of leaving the officer looking for an approver. |
| `pb_payrun_results` | 19.0.1.5.5 | **Compare payslips** / **So sánh phiếu lương** replaces wording that implied every employee was compared with the same preceding run. The comparison and workbook calculations stay the same. |
| `pb_learn` | 19.0.20.13.67 | Updates the lesson, example screen and button reference to match Results. |
| `pb_payroll_ai_insights` | 19.0.3.20.2 | Uses the same button name and explains the previous payslip rule in answers. |

These findings come from source review. On the Vietnamese screen the menu words are Đầu vào, Phiếu lương, Kết quả, Các đợt lương, Chi trả, Quyết toán, Điều chỉnh, Hồi tố, Phân bổ theo tỷ lệ, Thưởng and Khoản vay. Named action captions read the actual control and repeat the picture's wording across all voices. The Pay out phrases **Download approved file**, **The file the bank pays from, and the go-ahead to send it**, **Waiting for the bank file** and **See the request** have no exact Vietnamese entry in that module. The Inputs progress messages **Loading file and matching employees…**, **Validating rows…** and the server's **Send for approval** label can also remain in English. The Awards preview fragment **of these will be added to** may also stay English. Confirm the installed translations during recording.

Small display issues left alone include a leading separator when the payslip structure is empty, comma-separated amounts on Vietnamese payslips, abbreviated card amounts, dates shown as year-month-day, and the settlement card showing the department in place of the date when present. The scripts use full amounts and the settlement drawer's dates. No product notice is hidden.

## Selectors still to verify in the practice app

Run 3 reached the file upload in both languages. The other nine guides passed. Confirm the remaining steps and changed targets on the next practice run. Names, run IDs and translated months are matched inside the controls listed below.

| Screen | Controls and checks |
| --- | --- |
| Shared help | `.o_action_manager`, `.pbhub:not(.pbhub-off) > .pbhub-location`, `.pbr--embedded .pbr-head`, `.pbpd-picker-head`, `[data-coach="dl-slips"] .lane-h`, `.pbhvo-hint` and `.pbhvo-label`. Check both choices where available and the 1000 px change. |
| Inputs | `.pbm-cta button.go`, `[data-coach="iw-source"]` first `.iw-segbtn` and `select`, current month button in `.iw-periods` by its translated name, `.iw-root .iw-row2 input[type=date]`, `input.iw-in[type=number]`, `.iw-drop`, file chooser, `.iw-drop .fn`, `.iw-foot .primary` at each step, second `[data-coach="iw-review"] .pbim-gl`, `.iw-clear`, `.iw-done .iw-muted` with Bao. |
| Both payslip cases | `.psr-runsel` selected text, `.psr-card` with exact employee text, `.psr-card-nm`, `.psr-detail-nm`. For Lan check `.psr-detail-sub`, `.psr-bk-row`, `.psr-bk-code` and `.psr-bk-amt` for BASIC, LUNCH, PHONE, GROSS, SIEMP, HIEMP, UIEMP, PIT and NET. |
| Hold | Minh's `.psr-card-net`, `.psr-hold.off button`, `#psr-hold-reason`, `.psr-hold-hint`, `.psr-hold.ask button.primary`, `.psr-hold-chip`, `.psr-hold.on .psr-hold-why`, `.psr-hold-meta` and `.psr-hold.on button`. |
| Results | `.pbp-card`, `.pbp-card-name`, `.pbp-card-period`, hover-revealed `.pbp-open`, Minh's `.pbr-row`, `.pbr-emp-name`, first `.pbr-cell`, `[data-coach="rs-compare"]`, `.pbr-delta.up`, `.pbr-count`, `[data-coach="rs-head"] .primary` and workbook download. |
| Runs and Inbox | `.pbr-lane.l-draft .pbr-nm`, `[data-card]`, dialog named for the run, `.pbr-fig .net .full`, `.pf > button.pbr-btn.primary`, `.l-approval_pending` with the same card ID, `[data-coach="pk-route"] .who`, `[data-coach="pk-card-actions"] button.pbr-btn.primary`, `.pbam-req.is-mine`, `.pbam-amt`, first `.pbam-reqt > span`, `[data-coach="ai-drawer"]`, first `.pbam-fact`, `[data-coach="ai-approve"]` and Bao's `.pbam-tlrow .pbam-person:has(.pbam-ok)`. |
| Bank | `.pbpd-run-card` name `.nm` and dates `.pd`. Inside `[data-coach="dl-bank"]` check `.card-h .ttl`, `.c.ok`, `.c.excl`, `.pbpd-banks .active`, `.pbpd-field input`, `:scope > button.pbpd-btn`, `.pbpd-file .sub`, `.pbpd-file button` and download. |
| Settle and Adjust | `.pbl-card .nm`, `.jb`, `.pbl-card .ppl-id .nm`, `.wfdr` by name, `.pbl-dr__kv` labels `.k` and values `.v` in returned section order. Verify settlement date, period, totals and breakdown. On Adjust check `.pbl-tab.is-on`, `.wfdr-x`, second `.pbl-tab`, old and new amounts, difference, effective date, days and part-month amount. |
| Awards | `.inc-head-actions button.pbim-btn:not(.ghost)`, `.inc-modal`, `.inc-person input`, `.inc-person-row`, `select`, number and date inputs, `textarea`, `.inc-modal-foot button:not(.ghost)`, Lan's `tr` with `.inc-who`, `.acts button`, `.pbim-badge.ok`, `[data-coach="aw-put"]`, run `option`, `.inc-preview-sum`, `.inc-preview-table tbody tr`, confirmation footer and `.pbim-badge.info`. |
| Loans | `.pbln-head-actions button:not(.ghost)`, `.pbln-modal`, `.pbln-person input`, `.pbln-person-row`, first and last `.pbln-field .on`, both number inputs, month input, `.pbln-preview-sum`, `textarea`, `.pbln-modal-foot button:not(.ghost)`, `.pbln-drawer .pbln-badge.is-running`, `.pbln-dr-big` and `.pbln-dr-id h2`. |

## Offline checks

- `python3 -B tools/help-video/test/b1_seed.py` passed five offline tests. They cover both languages, pay calculations, reuse of the approved copy, locked slips and runs, independent decisions and a repeat bank pass. The tests use practice objects and the built-in formula converter. The optional external converter was unavailable.
- `python3 -B pb_help_videos/tests/office_offline.py` passed 19 tests. The 323 search examples cover all 40 guides, including at least eight positive questions per new guide, negative examples and employee versus officer results.
- `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js` passed 22 tests. Dummy exports covered all ten guides, 120 files, preservation of older rows, missing cases and excessive duration. The Awards date test also passed in Vietnam time.
- In `tools/help-video` all five scripts passed with `node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js`. The recorder test suite uses Playwright and ffmpeg-static from the sibling worktree through the same `NODE_PATH` as above. No packages were installed.
- `python3 -B -m unittest tools/tests/test_backoffice_review.py` passed 17 tests. Python compilation, JavaScript and shell syntax, 48 XML files, five JSON files, nine PO files and `git diff --check` passed. I compared the original 30 catalogue records with the starting revision and scanned the new scripts, search examples and catalogue for blocked wording.
- In `tools/help-video` with the same package path, `node --test test/b1-retries.js` passed seven checks. Both languages covered partial date updates and the uploaded period, scrolling before the outline and the loan schedule. Ten loan captions in three chapters fit the limit with simulated waits of zero or 6.5 seconds per step and 4.5 seconds of speech per step. Only the loan opts into early voice preparation.
- I ran offline checks only. The practice results above come from the supplied files. The company-switch and import access tests, two Inputs retries and final picture and sound review remain open. I preserved the supplied screenshots and recordings. The shared log could only be read from the cached branch because the fetch was blocked. The remote cleanup check was unavailable. No commit, push or deployment took place.

## Files changed

The supplied brief is unchanged. The list includes both handover files.

```text
docs/handovers/helpvideos/B1_NEEDS.md
docs/handovers/helpvideos/B1_PAY_VIDEOS_REPORT.md
pb_comp_ben/__manifest__.py
pb_comp_ben/models/oneoff_feed.py
pb_comp_ben/models/pb_incentives.py
pb_comp_ben/static/src/js/incentives_board.js
pb_comp_ben/tests/__init__.py
pb_comp_ben/tests/test_award_runs.py
pb_help_videos/__manifest__.py
pb_help_videos/data/catalog.json
pb_help_videos/static/src/office.js
pb_help_videos/static/src/office.scss
pb_help_videos/tests/offers.test.cjs
pb_help_videos/tests/offers.tsv
pb_help_videos/tests/office.test.cjs
pb_help_videos/tests/office_offline.py
pb_help_videos/tests/test_videos.py
pb_help_videos/videos.py
pb_hr_payroll_formula/__manifest__.py
pb_hr_payroll_formula/models/payroll_import_batch.py
pb_hr_payroll_formula/tests/__init__.py
pb_hr_payroll_formula/tests/test_import_journal.py
pb_import_wizard/__manifest__.py
pb_import_wizard/i18n/vi_VN.po
pb_import_wizard/static/src/js/import_wizard.js
pb_learn/__manifest__.py
pb_learn/static/content/learn_content.json
pb_learn/static/src/anchors.json
pb_learn/static/src/engine/screens.js
pb_payroll_ai_insights/__manifest__.py
pb_payroll_ai_insights/models/payroll_ai_engine.py
pb_payrun_results/__manifest__.py
pb_payrun_results/i18n/vi_VN.po
pb_payrun_results/learn_manifest.py
pb_payrun_results/static/src/xml/payrun_results.xml
tools/help-video/README.md
tools/help-video/cases/office.back-pay-and-part-months.js
tools/help-video/cases/office.check-a-payslip.js
tools/help-video/cases/office.check-final-pay.js
tools/help-video/cases/office.compare-with-last-month.js
tools/help-video/cases/office.download-the-bank-file.js
tools/help-video/cases/office.give-a-loan.js
tools/help-video/cases/office.hold-someones-pay.js
tools/help-video/cases/office.load-pay-data.js
tools/help-video/cases/office.pay-a-bonus.js
tools/help-video/cases/office.send-run-for-approval.js
tools/help-video/export-catalog.js
tools/help-video/export-media.sh
tools/help-video/kit.js
tools/help-video/office-cue.js
tools/help-video/office.js
tools/help-video/pay-story.js
tools/help-video/reset.sh
tools/help-video/run.js
tools/help-video/seed/README.md
tools/help-video/seed/b1.sh
tools/help-video/seed/seed.py
tools/help-video/test/b1-retries.js
tools/help-video/test/b1_seed.py
tools/help-video/test/export.js
tools/help-video/test/office.js
```

## Fix round 1

Rebuild **B1 main in English and Vietnamese**. Keep both current bank snapshots. There is no B2 rebuild for this fix. Record seven pictures across four cases. These instructions replace the earlier retry notes for this round.

### Product checks and changes

| Item | What changed |
|---|---|
| A1 · Payroll import | Both the payslip and pay run receive the batch journal ID when the accounting fields are installed. The lookup checks write access to the batch and the selected company. A payroll operator without journal access can resolve only a matching ID within that company. A supplied journal from another company is rejected. The returned record, slip creation and run creation retain the operator's rights. No accounting permission was added. |
| A2 · Failed import | The English and Vietnamese wizard stops offering the same failed submission. **Open batch** shows the original file's status. **Start again** clears the upload and returns to step one. Check the batch first, especially after a lost response. Successful and pending submissions still reach their usual final screen. |
| A3 · Learn | Updated the English and Vietnamese Results lesson in `docs/tutorial_poc/author/data.js`. Regenerated the six outputs with `python3 docs/tutorial_poc/author/tools/gen_learn_data.py`. The generator owns the practice section of `anchors.json`. The existing Results entry is curated and already correct. The anchor file stayed identical. Batch 2 had no edits to generated Learn files. |
| A4 · Awards | The owner approved the first day of **next month** on 30 December. The UTC calculation stays in place. The picker, preview and confirmation ignore missing slip companies, use the scheme when no live slip names a company and still reject any known company outside the selection. The message distinguishes an unselected company from a deleted run. |
| A5 · Help videos | The library follows the actual screen. All 30 office guides group under Payroll (12), People (3) or Workforce (15). An unknown screen has a translated **Help videos** fallback. Access checks and media details are unchanged. |
| A6 · Results | The first tip keeps at least eight pixels clear of the workspace heading and sticky bar. It reserves space while **Show me how** loads. The placement test used simulated rectangles at 1280, 1440 and 1920 pixels. |
| A7 · Add employee | No change to the form, compact button, header styles or placement. The existing hire checks passed. The accepted 95.75 px heights at 390, 360 and 320 px are the reviewer's figures. They were not remeasured in the app. |

**Why the rollback is in the wizard.** Loading, matching and validation do not need accounting entries. The contract journal has no search default. The accounting extension searches for a general journal on both payslips and runs when the field is omitted. Its slip creation also gives a caller's context journal priority, so the import removes that override. The normal import creates draft slips. Ordinary confirmation does not post a journal entry. Explicit ledger posting is separate and retains its normal permissions.

The existing per-row rollback keeps good rows when a single line fails. It does not protect the later creation of the run. The wizard catches a failure to return a summary, so it now puts just the processing call inside a savepoint. An exception undoes the whole attempt before the wizard reads the summary. Earlier validation remains intact. Immediate approvals already undo a failed application inside the approval engine. The wizard now recognises the saved reason for that failure and preserves the approval history. Waiting approvals and successful imports are unchanged.

**Learn generation detail.** Comparing fresh builds with the old and new author source produced exactly six changed strings in the Results step (title, button and instruction in two languages) plus the content version. The checked-in bundle already contained those six strings. Its raw diff against this worktree also picks up two existing Vietnamese pay-run sentences repeated in five places and the version. The source already uses “chế độ lương” and the back-office terminology test requires it. I kept that source intact and kept the reproducible generator output. The six-file `--check` passed.

**B1 · Search.** Added 81 questions, including the three reported Vietnamese questions. Every Pay and Time guide has at least two new Vietnamese and two new Indonesian questions. The 520-question test checks the exact answer or that no guide is offered. Indonesian approval requests now find **Send a pay run for approval and approve it**. Replaced one misleading Indonesian search phrase on the earlier payroll guide in its case and catalogue. Its picture and sound stay unchanged.

### Pictures to replace

| Item and case | Screens | Practice setup and recording checks |
|---|---|---|
| C1 · `office.compare-with-last-month` | English and Vietnamese | Both months now use signed payslip lines. Minh's basic pay rises from 17,500,000 to 18,000,000 VND. Gross and take-home pay rise by 500,000 VND. The three insurance amounts and tax stay the same. Both the seed and case check the differences. The caption explains the increase. |
| C2 · `office.give-a-loan` | English and Vietnamese | Choose the repayment input through the Loans setting before validating and activating the draft. After moving staff, retire only the replaced Sunrise scheme through its normal three approvals in the disposable main copy. Loans checks every active company scheme, even one nobody still uses. The original pay rules are unchanged. The script scrolls the real dialog to the borrower heading and then to the reason and buttons. It checks the schedule, repayment settings and absence of the warning after saving. |
| C3 · `office.download-the-bank-file` | Vietnamese only | The case requires **Tiền chi ra**, splits the long instructions and ends with a separate caption on the refreshed filename. The page has no separate downloaded badge. The script verifies the actual download, filename, byte count, matching approval and that no money was released. Keep the existing English picture. |
| C4 · `office.pay-a-bonus` | English and Vietnamese | The draft includes the bonus in gross and take-home pay. The seed checks the actual Awards setting against the input before activation, then checks the run the dialog previews first. The case rejects a bad first preview and checks that Lan's one 500,000 VND bonus reaches her payslip. |

### Commands for this round

Use the current practice modules, matching file store, private `HV_PASSWORD` and today's original English and Vietnamese office snapshots as described above. With the practice app stopped, run from the worktree root. Each main command seeds twice and saves its own snapshot.

```sh
sh tools/help-video/seed/b1.sh en main &&
sh tools/help-video/seed/b1.sh vi main &&
sh tools/help-video/seed/b1.sh serve
```

Reuse `hv_b1_bank_vi` for the Vietnamese bank picture with the current translations. No bank seed change is needed. If the practice month has changed or the snapshot is missing, rebuild the relevant original first and run `sh tools/help-video/seed/b1.sh vi bank` before starting the app. B2 still needs its normal first preparation if it has never been seeded. Use the [Time report](B2_TIME_VIDEOS_REPORT.md) for that separate session.

In a second terminal from the worktree root, use the existing private account map. The recorder restores the matching snapshot before each picture.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
test -f accounts.local.json || ln -s "$NODE_PATH/../accounts.local.json" accounts.local.json
export HV_BASE=http://127.0.0.1:8169
node run.js office.compare-with-last-month --lang all &&
node run.js office.give-a-loan --lang all &&
node run.js office.pay-a-bonus --lang all &&
node run.js office.download-the-bank-file --lang vi
```

### Versions and verification

| Module | Previous | New |
|---|---|---|
| `pb_hr_payroll_formula` | 19.0.1.176.6 | 19.0.1.176.7 |
| `pb_import_wizard` | 19.0.1.4.3 | 19.0.1.4.4 |
| `pb_comp_ben` | 19.0.1.8.4 | 19.0.1.8.5 |
| `pb_payruns` | 19.0.3.6.8 | 19.0.3.6.9 |
| `pb_help_videos` | 19.0.1.5.0 | 19.0.1.5.1 |
| `pb_learn` | 19.0.20.13.69 | 19.0.20.13.70 |

- **52 Python tests passed.** The help suite passed 20, the new offline import and company checks passed five, the Pay and Time seeds passed seven and three, and the back-office review passed 17. The Pay seed tests used the built-in formula fallback. The import tests run the production wizard and processing methods with simulated storage, file loading, validation and accounting defaults. They verify both required journal IDs, refusal outside the company, rollback after slip creation, a clean retry and a blocked approval.
- **42 JavaScript tests passed.** These cover the library, placement, both wizard exits, the next-month date, search, recording cases and exports. All five separate caption, error, phone, office and voice suites passed using the sibling packages. Both catalogue preparation passes preserved the 50 rows and media details.
- The three Learn authoring suites, generation check, syntax checks, 94 XML files, seven JSON files, 12 translation files, viewer-text scan and `git diff --check` passed. Existing translation header warnings remain. Help styles compiled with the shared tokens and a stand-in for the visually hidden mixin.
- **Still to verify in practice.** Added database tests for the restricted payroll operator, both forced failures and Awards company changes. The brief excludes running the app, database or recorder. Those tests, real double seeding, Chrome measurements, recordings, timing and final picture and audio review remain unverified. No commit, push or deployment was made.

### Leftovers from the review

Listed only. No cosmetic changes were made for these items.

- “Commit”, “Formula configuration”, “2026-12-01 → 2026-12-31”, “₫-1,440,000”, “Choose a payrun”, “Kết quả mở”, “₫50,155,500 VND” and `{account_last4}{birth_year}`.
- “Ready To Check”, “1 settlements”, “Retro/Proration/Delta/Trace”, “Nothing matches “” here”, “1 of 0 awards” and the raw `INCENTV` code in the bonus warning.
- English text remaining on Vietnamese screens, the cut-off Settle label in the Vietnamese side menu, “January 2027” in the Vietnamese month picker and the extra 2–3 px of bar height at widths of 1280 px or more with the full button.
