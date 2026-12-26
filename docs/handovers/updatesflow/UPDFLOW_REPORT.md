# People › Updates flow

## Bulk import follow-up

Add employee → **Bulk import** opens **What to update** with five choices. Step 2 offers **Show filters** for Change existing people, One-off pay, Leave opening balances and Year-to-date figures. The shared People panel sits between the step rail and the sheet on wide screens. At narrower container widths it stacks above the sheet.

The panel starts closed. Employee search, country of work, contract status, payroll readiness, department and the other available sections use the Records filter service. Hiding the panel preserves the selection and leaves its chips visible. Choosing another job starts a fresh selection. The new-employee workbook stays blank. The chooser checks access to Updates, while the existing new-hire permissions and approval rules still apply when hiring.

In Chrome, a department selection reduced the local preview from 30 to 12 people. Each of the four download buttons produced an XLSX with exactly one matching DEMO employee when filtered by a unique work email. A search matching nobody disabled Download and kept Upload available. Inside the People hub, the panel sat between the rail and the sheet at 1440 and 1280 pixels. It stacked above the sheet at 1024, 820 and 390 pixels. All five widths had zero horizontal overflow. The studio return link, headers-only job and revised clickable prototype entry also passed. Vietnamese and Indonesian Chrome users saw the translated studio button, job heading and both filter controls. The focused suite reported zero failures or errors in 25 cases. The large-company latency case uses its separate fixture as described below.

The follow-up implementation is `40ba6b2a0`, merged into `19.1` at `52faaa399`. The small landing change also updates the existing studio access check so people with access to Updates can reach the chooser. The People filter uses the existing export parameters. UF39 records these owner-approved revisions.

| Full suite | Before follow-up | After follow-up | Failures / errors |
| --- | ---: | ---: | --- |
| Updates | 270 | 271 | 0 / 0 |
| Records | 120 | 120 | 0 / 0 |
| Add employee | 182 | 182 | 0 / 0 |
| Total | 572 | 573 | 0 / 0 |

The separate preview test on 2,027 visible employees passed after the three suites finished. Change existing people initially took 523 ms with the suites running. Three further measurements on the same fixture, with the data cache cleared before each call, gave the following times in milliseconds.

| Add new employees | Change existing people | One-off pay | Leave opening balances | Year-to-date figures |
| --- | --- | --- | --- | --- |
| 168, 150, 150 | 233, 249, 248 | 240, 245, 248 | 240, 253, 246 | 90, 79, 91 |

### Follow-up release

The normal release of `52faaa399` returned `RESULT: OK`. Deployment notes were clear and the server reported zero active users in the previous 15 minutes on payobook, rize and sudima. Both trees matched the commit, and both installed versions matched their manifests on all five databases. Updates moved from `19.0.1.10.0` to `19.0.1.11.0` and Add employee from `19.0.1.9.4` to `19.0.1.9.5`.

Payobook, p0clone, rize and sudima returned HTTP 200. The private template returned HTTP 200 internally and the expected 404 publicly. The five upgrade logs and service log contained zero new errors or tracebacks. Each site served two rebuilt login assets. Chrome also fetched Payobook’s published backend bundle and stylesheet and found the new entry, filter controls and layout.

```text
02:22:56 version sudima pb_new_hire installed 19.0.1.9.5
02:22:56 STEP verify took 1s
RESULT: OK
```

The verification entry in `/opt/deploy-notes.md` is

```text
2026-11-29 02:24 UTC | Codex UPDFLOW | NOTE | pb_updates,pb_new_hire | payobook,payobook_template,p0clone,rize,sudima | verified normal release 52faaa399, trees match, versions 19.0.1.11.0 and 19.0.1.9.5 x5, two rebuilt login assets per site plus Payobook backend JS and CSS in Chrome, zero service or upgrade errors | five HTTP 200 (template internal, public 404), run pbrel-20261129-022057-7572
```

Chrome then ran both published Payobook bundles against the isolated local DEMO database. Clicking Bulk import opened the five-job chooser with nothing preselected. Change existing people opened the department filter. A search with zero matches disabled Download, hiding the panel preserved the search, and Upload remained available.

### Signed-in live walkthroughs

The owner signed in to Chrome MCP on Payobook, Rize and Sudima. All three walkthroughs finished with zero browser console errors.

| Site and walk | Observed result |
| --- | --- |
| Payobook · Bulk import (W13) | Add employee opened the step 1 chooser with five jobs and none selected. The Add employee link and Close both returned to the studio. Reloading the chooser opened Updates home. |
| Payobook · existing people | Show filters opened the department section. A search with no matches disabled Download. After Hide filters, Download stayed disabled and Upload remained available. |
| Payobook · new-employee download (W3) | The blank-sheet job had no employee filters. After selecting a pay scheme, the downloaded XLSX had zero data rows and all 16 headings matched the preview data. Chrome displayed nine in workbook order and marked three as required. All 23 available schemes listed zero pay items. The positive pay-item case was verified on the local DEMO fixture. |
| Payobook · upload and replace (W5) | The one-row DEMO workbook showed the reading state, went straight to step 4, and marked Match columns “Done for you”. Back on step 2, the green tag confirmed automatic matching. Replace read the workbook again and returned to Review. The screen showed “Saved as a draft”. The walk stopped there. No employee was created and no changes were applied. |
| Rize and Sudima · inspection | Each site showed five jobs at step 1. Change existing people opened the sheet preview at step 2. Show filters opened the panel with a Department section and Hide filters closed it. The visits created no records and downloaded no workbooks. |

## Original build and release

**Released to all five databases from `19.1` at `9950079ed`. The release script returned OK.** The design-pack commit is `f5ce56a7e`, based on `62368fcdc`. Updates moved from `19.0.1.9.0` to `19.0.1.10.0` and Add employee from `19.0.1.9.3` to `19.0.1.9.4` in the merged code.

People → Updates → New update opens the five-step flow in the tested build. Add employee → Many at once opens the new-employee sheet directly on step 2. The feature commits are `12aa7e8f8` (job, sheet and entry), `74877f0a5` (matching and review), `49badd545` (apply, done, home and drafts), and `409cf38c0` (translations, accessibility and evidence).

## Baseline

The original screen was checked in Chrome MCP on a local copy. All four kinds opened Review directly for their downloaded workbook and Match columns for an own-headings CSV. All eight routes passed. Chrome reported one existing application-manifest icon-size warning and no desk errors. Before editing, the five downloads were captured as SHA-256 digests of sheet names, sheet visibility, cell positions and values, and comment text and authors. Only these digests are needed for comparison.

The module suites use the local runtime with separate HTTP ports, the standard addons, the fresh worktree and a private database cloned from a local QA fixture. The SQL database and matching filestore are local to the test. The test command is

```sh
"$runtime/venv/bin/python" "$runtime/odoo/odoo-bin" -c "$runtime/odoo-local.conf" \
  --addons-path="$runtime/odoo/addons,$runtime/odoo/odoo/addons,$worktree" \
  -d "$test_db" -u pb_updates,pb_records,pb_new_hire --test-enable \
  --test-tags /pb_updates,/pb_records,/pb_new_hire --http-interface=127.0.0.1 \
  --http-port=8731 --gevent-port=8732 --max-cron-threads=0 --stop-after-init --log-level=test
```

Observed test starts on the baseline were `pb_updates` 246, `pb_records` 120, `pb_new_hire` 182. The runner reported 0 failed, 0 error(s) of 548 tests when loading database 'updflow_baseline'.

### Suite counts

| Checkpoint | Updates | Records | Add employee | Total | Failures / errors |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline `f5ce56a7e` | 246 | 120 | 182 | 548 | 0 / 0 |
| P1 `12aa7e8f8` | 260 | 120 | 182 | 562 | 0 / 0 on repeat |
| P2 `74877f0a5` | 264 | 120 | 182 | 566 | 0 / 0 |
| P3 `49badd545` | 268 | 120 | 182 | 570 | 0 / 0 |
| P4 `409cf38c0` | 270 | 120 | 182 | 572 | 0 / 0 |

Counts are framework test totals. From P1 onwards the small database skips the large-company check. The dedicated database supplies that result. There were no baseline failures.

## Findings from the original screen

- The Add employee heading requests Manrope, Inter, system-ui and sans-serif, in that order. Chrome rendered Inter in the local studio. The measured width of the heading sample was 259.424 px with both the declared stack and Inter. The other three choices each measured differently.
- A direct visit to the People hub, followed by its Updates lens, mounted the embedded desk. The hub showed no back chip with an empty breadcrumb history.
- Many at once opened the original blank new-employee sheet. Refreshing that action returned to Updates home and closed the blank-sheet fold.
- The prototype was walked through Done for all five jobs, both arrival points and the own-headings match. It logged no browser warnings or errors. The owner requested that the design pack's evidence screenshots be retained.

The administrator's local Updates catalogue contained all 11 blank-sheet field IDs. The download still determines their order and whether an advance column exists. The only related coach entry found was the Add employee source picker, whose Many at once description remains accurate.

### What Apply returns

The existing Apply implementations were checked in Records and Updates. Ordinary refusals carry `ok` and `msg`. A no-change success can carry `nothing` and zero IDs. The following are the top-level fields used across successful routes. Some fields occur only when the sheet contains that type of change.

| Job | Fields |
| --- | --- |
| Change existing people | `ok, apply_id, apply_ids, written, people, items, counts, refused, skipped_same, reference, pending, scheduled, start_date, request_id, state, with_whom, route, block_note, lane, details_now, lanes, batch_id, batch_name, skipped_off_scheme, off_scheme`. Splitting by date adds `parts`. A scheme change adds `schemes, nothing`, with `only_schemes` for a scheme-only submission. |
| Add new employees | The lasting-change fields for the submitted rows, plus `joiners, joiners_added, joiners_waiting, joiners_not_added`. |
| One-off pay, leave and year-to-date | All three return `ok, kind, batch_id, batch_name, apply_id, reference, pending, approved, request_id, with_whom, route, written, values, people, refused, off_scheme, skipped_off_scheme` on the normal success path. |
| One-off pay | Adds `month, month_label, earn, take, block_note, not_used`. |
| Leave opening balances | Adds `cutover, cutover_label, not_set, undoable, permanent, days_total, days_label, hours_total, hours_label`. |
| Year-to-date figures | Adds `covers_to, covers_label, tax_year, tax_year_label, not_set, cleared, replaced`. |

## Phase 1 verification

Updates finished its final full run with zero failures and errors in 260 cases. Records and Add employee finished their full runs with zero failures and errors in 120 and 182 cases respectively. The 2,000-person timing case runs on its dedicated fixture. At this checkpoint Updates is `19.0.1.10.0` and Add employee is `19.0.1.9.4`.

- Records completed all 120 baseline cases. Add employee completed all 182 in a clean repeat. In the first parallel run its existing place-search timing case measured a 322 ms median against a 300 ms limit. The timing case and the complete module passed on repeat.
- The first focused run identified two fixture problems. T-04 used the workstation date instead of the desk’s cutover date, and T-08 used an unsupported tuple in the test framework’s exception helper. Both were corrected before the passing runs.
- The focused suite ran 14 cases with zero failures and errors. T-07 uses the 2,000-person fixture separately. T-06 checks five captured workbook signatures on an independent database without the tests’ transient companies. The checked-in signatures are in `pb_updates/tests/fixtures/updflow_workbooks.json`.
- W1 covered all five jobs and arrow-key navigation. In the restricted company, a viewer saw the hire, one-off and payroll refusals. The employee change still offered Upload and disabled Download. A separate disposable database with no eligible leave type showed the leave refusal.
- W2 covered all topics and the empty selection. W3 opened the actual XLSX from a chosen pay scheme, compared all 16 headings with the service, and checked the nine visible headings in workbook order. Exactly three were starred.
- W4 covered options and downloads for one-off pay, leave and year-to-date, including rejection of an out-of-range leave date. W5 and W6 confirmed automatic matching, custom matching, the two file badges and automatic rereading after a pay-month change. A bad workbook showed its reason, Choose another file recovered, and Replace opened the picker and read the new CSV.
- W13 confirmed that both Add employee and Close return to the studio. Reload went to Updates home, matching the baseline. Each walk logged the existing site manifest icon warning only.
- Rail navigation follows DESIGN §4.2. Once matching is valid, clicking Review runs the ordinary review transition. A read-only user can inspect Apply and see the existing permission explanation. The handover’s suggested predicates would disable these rail destinations.
- Comparing steps 1 and 2 with the prototype exposed an outline around a programmatically focused heading and excess space between the preview title and counter. Both were corrected. Keyboard controls retain their indigo focus ring. Evidence is in [step 1](shots/compare-step1.png), [step 2](shots/compare-step2.png), [the file card](shots/sheet-read.png), [restricted roles](shots/roles-disabled.png) and [the studio entry](shots/entry-add-employee.png).

The controlled failure walks ran in local Chrome. A delayed headings request could not replace a newer selection. A failed preview left both file buttons usable. The initial load showed five skeleton rows. After a failed load, Try again took the studio visitor to the new-employee sheet, while Back to Updates opened home. A file with 10,001 data rows showed the 10,000-row limit, and the rail stayed disabled during reading.

All five original downloads were called from the design-pack commit for both Vietnamese and Indonesian. Every preview column matched the original workbook in all ten comparisons. The first three headings were `Employee code`, `Name`, and `Work email` in both languages. The Vietnamese browser showed the same headers as its actual downloaded workbook. The owner confirmed that the translated interface must show the existing workbook labels verbatim.

For the phase suites, each module ran on a separate clone using the same command with `-u "$module" --test-tags "/$module"` and an unused local port. The dedicated latency run used `UPDFLOW_TIMING_FIXTURE=1` and `--test-tags /pb_updates:TestUpdateFlow.test_07_large_preview_latency`. The matching-workbook run set `UPDFLOW_WORKBOOK_BASELINE` to the checked-in signature file.

### T-07 preview time

The fixture contained 2,027 visible people, including 2,000 synthetic employees. Three calls per job were timed with the ORM data cache invalidated between calls. Times are whole milliseconds.

| Job | Column count | People in file | Three timings |
| --- | ---: | ---: | --- |
| new | 15 | 0 | 138, 111, 136 |
| change | 100 | 2027 | 215, 249, 250 |
| oneoff | 4 | 2027 | 241, 243, 235 |
| leave | 8 | 2027 | 214, 237, 213 |
| ytd | 10 | 2027 | 88, 72, 86 |

The lasting preview used its approved approximate count. An early one-off preview reached 652 ms while three suites ran in parallel. The final implementation uses the schemes represented in the sheet to skip catalogues that could not contribute a displayed code. Shared labels still follow workbook order. The focused suite and the timing table above used the final implementation.

## Phase 2 verification

Phase 1 shipped to the feature branch at `12aa7e8f8`. Match columns now puts guesses, missing destinations, duplicates and manually changed columns above the fold. Confirming a guess queues a draft save. Returning to Review with the same mapping preserves cell fixes and the new-employee choice. Changing a destination triggers a fresh review.

The Review headline, problem band, filter pills and colours popover surround the existing grid. The grid, row template, inline editor and person finder matched their original canonical XML hashes. The desk retained all six original exports and the review module retained all 36.

- W7 verified the guess confirmation, editable folded rows, a duplicate target and the missing-person-column refusal. [Match problems](shots/match-problems.png)
- W8 verified filter state, dismissal of the colour key by Escape and outside click, focus restoration after a keyboard correction, person search, and Continue with a mixture of valid changes and unresolved rows. [Review comparison](shots/compare-step4.png)
- W9 verified the automatic new-employee switch, a per-row look-alike refusal and an explicit opt-out across Back and forward. [New-employee switch](shots/new-opt-out.png)
- Side-by-side inspection exposed an empty pay-scheme label when no schemes were found and a plural row count for a one-row workbook. Both were corrected. The real grid carries the field labels, lane tags and editable cells specified in the design. [Match comparison](shots/compare-step3.png)
- W9 also removed hiring rights from a disposable user after that user selected Add new employees. Review displayed the real server refusal beneath the switch. The account could still review its custom file. No employee was created.
- A real template with 201 distinct new people showed the 200-person refusal under the switch and left it off. A custom workbook with only recognised value columns exposed both destinations alongside the missing-person refusal.
- T-13 through T-16 passed, including draft round-tripping, the joiner cap, matching an existing employee and the upload metadata. The complete focused set finished with 18 passing cases.

All three full suites passed at the Phase 2 checkpoint. Updates ran 264 cases, Records ran 120 and Add employee ran 182.

## Phase 3 verification

Phase 2 was pushed at `74877f0a5`. Apply now shows the name, one list of outcomes, timing controls, and the relevant undo or approval condition. Done uses the original result, including employees waiting for approval, and disables all five completed rail steps. The five shared job tiles now open the selected sheet directly from home. The job travels with the draft’s existing choices.

- W10 reached Done for all five jobs in the local DEMO company. The lasting change applied to one employee and Undo succeeded. A future date exposed both choices about what waits. The new-hire, one-off, leave and year-to-date jobs returned the company’s pending-approval results. The awaiting-approval states displayed their actual actions. [Apply comparison](shots/compare-step5.png) and [Done comparison](shots/compare-stepdone.png)
- W11 reopened the same new-employee job at Review and preserved an explicit opt-out. W12 verified all five home shortcuts, their completed first step, and both Switch and Keep with a saved file.
- Holding an approval lookup in Chrome showed the Checking chip. A controlled send failure kept the name and outcomes, restored the primary action and made the server-safe retry available. The sending state disabled the form and navigation.
- A local company with a single eligible user produced the real blocked bank-approval outcome. Its rose chip retained the server explanation as a tooltip and offered the setup link returned for this user. [Blocked approval](shots/bank-approval.png)
- The original personal and pay lanes can split between immediate application and approval. For this case, the short reassurance says only the parts sent for approval wait. It avoids promising that every value waits.
- T-17 through T-20 checked the template calls and expressions, icon registry, stylesheet selectors and asset order. The complete focused set passed all 22 cases.
- A draft written without a job key reopened under Change existing people at Match. The notice used the shortened heading. [Earlier-format draft](shots/draft-continued.png)
- Prototype comparison led to placing the timing summary beside the date buttons, restoring legibility to the disabled completed rail and sizing result badges to 38 px. The complete `applyNow` method matched the original implementation byte for byte.

All three full suites passed at the Phase 3 checkpoint. Updates ran 268 cases, Records ran 120 and Add employee ran 182.

## Phase 4 verification

Phase 3 was pushed at `49badd545`. Both language catalogues parsed with the framework’s PoFileReader. T-23 verified all 202 distinct English terms in the new script and template, their translations, and the markers required to load them in the browser. The Indonesian catalogue also covers the inherited review, date, approval, and confirmation wording used in the flow. T-24 followed the shared templates used by the four working steps and found no text node above 16 words. No text-node exemptions were used. The normal focused run completed with zero failures and errors. It runs 23 cases and skips T-07 on the small company. The numbered T-07 test passed separately with its 2,027-person fixture. Between those runs all 24 numbered cases executed. A second complete run of Updates on the final templates finished with zero failures and errors in 270 cases.

### Removed stylesheet rules

Compared the original template names at the design-pack commit with current runtime usages. For each selector listed below, a repository-wide literal search across XML, JavaScript and Python found no remaining caller. All six current Updates XML files were also included in the source scan. Dynamic suffixes and grouped selectors with surviving callers were retained. Both stylesheets compiled after removing 86 rule blocks.

To repeat a check, replace CLASS with the exact class name and run `rg -n --pcre2 '(?<![\w-])CLASS(?![\w-])' -g '*.xml' -g '*.js' -g '*.py' -g '!**/tests/**'`.

- `pbu-apply`, `pbu-apply-off`, `pbu-attend`, `pbu-attend-t`, `pbu-box`, `pbu-count`, `pbu-counts`, `pbu-dl`.
- `pbu-done-ic`, `pbu-dot`, `pbu-draftsaved`, `pbu-drop`, `pbu-drop-err`, `pbu-drop-over`, `pbu-filters`, `pbu-flow-h`.
- `pbu-forwhom`, `pbu-hidden`, `pbu-hint`, `pbu-kind`, `pbu-kind-card`, `pbu-kind-t`, `pbu-kinds`, `pbu-lane`.
- `pbu-lane-ic`, `pbu-lane-n`, `pbu-lane-t`, `pbu-lanecard`, `pbu-lanecard-ic`, `pbu-lanecard-out`, `pbu-lanecard-t`, `pbu-lanecards`.
- `pbu-lanecards--new`, `pbu-lanecards-h`, `pbu-lanes`, `pbu-leave-card`, `pbu-leave-date`, `pbu-leave-types`, `pbu-month-pick`, `pbu-mt`.
- `pbu-mt-head`, `pbu-mt-how`, `pbu-n`, `pbu-newchoice`, `pbu-newchoice-ic`, `pbu-newchoice-t`, `pbu-newsheet`, `pbu-newsheet-b`.
- `pbu-newsheet-h`, `pbu-newsheet-t`, `pbu-prog`, `pbu-samples`, `pbu-split`, `pbu-step`, `pbu-step-l`, `pbu-steps`.
- `pbu-steps-bar`, `pbu-tile`, `pbu-tile--leave`, `pbu-tile--oneoff`, `pbu-tile-d`, `pbu-tile-off`, `pbu-tile-t`, `pbu-tiles`.
- `pbu-toolbar`, `pbu-topic`, `pbu-topic-t`, `pbu-topic-warn`, `pbu-topics`.


### Browser evidence

| Walk | Result |
| --- | --- |
| W14 | All five steps and Done fitted the Updates lens at [1440](shots/hub-1440.png), [1280](shots/hub-1280.png) and [1024](shots/hub-1024.png) pixels. The rail moved to the top at 884 pixels of available desk width. Switching lenses returned to home. Continue reopened Review. |
| W15 | All six screens fitted the standalone desk at [820](shots/standalone-820.png) and [390](shots/standalone-390.png) pixels. Across the 30 stage and size combinations the page had zero horizontal overflow. The header stayed fixed during scrolling and the footer remained accessible. |
| W16 | Real [Vietnamese](shots/vi_VN-flow.png) and [Indonesian](shots/id_ID-flow.png) users went through all five steps and Done. Each applied and undid one local DEMO change. Repeated with the browser translation cache cleared. Topic names, lane counts, the column fold and the result link were checked after translation corrections. Workbook and uploaded source column names preserve their spelling. |
| W17 | A keyboard-only new-employee walk selected a job, uploaded an XLSX through Chrome's file chooser, matched, edited a cell, reviewed and reached Done. Ctrl+Enter ran each available primary action. Inside the fix row it stayed in Review. [Review](shots/compare-step4.png) |
| W18 | With Chrome's reduced-motion setting on, the flow controls had no running animation or transition. A records viewer could upload a leave sheet, inspect Apply and read the HR officer requirement. The form offered no Apply button. A lasting sheet with every value refused correctly stopped at Review. [Role evidence](shots/roles-disabled.png) |

An additional leave walk cleared all selected types, picked one again, received an actual server refusal on Download and successfully retried. The native console recorded the pre-existing application-manifest icon-size warning throughout. There were no new flow exceptions on the successful walks.

### Design assessment and decisions

- **Word rule (R2), 9/10.** Each step asks one main question. The upload card keeps the design's exact eleven-word file-format helper. Some run-time server refusals can exceed the generic helper budget. Their full text stays visible as required by DESIGN §14. Topic, leave and approval explanations are available on hover and through accessible descriptions. Chrome verified the topic descriptions were readable without adding visible words. No added working-step paragraph or static word-test exemption was needed.
- **Design quality (R4), 9/10.** Compared all five steps and Done side by side with the prototype. The three required headings, the changing sheet preview, keyboard focus, and the mobile navigation matched their intended jobs. Real field and approval names change line breaks. The enclosing product navigation and studio font metrics differ from the standalone prototype. The existing review grid retains its field captions and lane badges. [Job](shots/compare-step1.png) · [Sheet](shots/compare-step2.png) · [Match](shots/compare-step3.png) · [Review](shots/compare-step4.png) · [Apply](shots/compare-step5.png) · [Done](shots/compare-stepdone.png)
- The preview reserves space for required headings and a selected scheme item while preserving workbook order. The translated interface uses the workbook's exact headings by owner decision. The five jobs still use the original four server kinds, draft steps, file readers, matching, approvals and Apply paths.
- The owner asked to keep the design-pack evidence screenshots. These are the only test images retained in the repository.
- New ledger entries UF24–UF38 cover heading order, export and draft rights, reload behavior, fixture dates, draft persistence, workbook language, layout measurement, match restoration, role changes, legacy drafts, mixed approval lanes and the final accessibility and language checks.

## Release result

The first server read was the required 40 lines of deployment notes. The original release check passed. An initial manual check wrongly reported an open START because an older DONE entry had fewer columns. The matching DONE was present, the owner received the correction, and no server change took place during that check.

The presence check immediately before launch counted zero users active in the previous 15 minutes on payobook, rize and sudima. The release ran under `WHO="Codex UPDFLOW" tools/release.sh normal pb_updates,pb_new_hire`. It took 120 seconds, including 107 seconds of service downtime. The existing nightlies satisfied the script's backup check.

| Database | Updates | Add employee | HTTP check | Rebuilt login assets |
| --- | --- | --- | --- | ---: |
| payobook | 19.0.1.10.0 | 19.0.1.9.4 | 200 | 2 |
| payobook_template | 19.0.1.10.0 | 19.0.1.9.4 | 200 internal, 404 public as required by the release script | 2 |
| p0clone | 19.0.1.10.0 | 19.0.1.9.4 | 200 | 2 |
| rize | 19.0.1.10.0 | 19.0.1.9.4 | 200 | 2 |
| sudima | 19.0.1.10.0 | 19.0.1.9.4 | 200 | 2 |

Both deployed trees independently matched the merged commit across all file paths and contents. The SHA-256 digests started with `520106509661` for Updates and `1d1112bd0108` for Add employee. All ten installed versions matched their manifests. Each site served the two rebuilt login assets. Verification found zero ERROR, CRITICAL or Traceback lines across the five upgrade logs and the service log from release start. The private template kept its expected public response.

The tail of the release output was

```text
01:08:07 version sudima pb_new_hire installed 19.0.1.9.4
01:08:07 STEP verify took 1s
RESULT: OK
```

The verification entry in `/opt/deploy-notes.md` is

```text
2026-11-29 01:08 UTC | Codex UPDFLOW | NOTE | pb_updates,pb_new_hire | payobook,payobook_template,p0clone,rize,sudima | verified normal release 9950079ed: both trees match, installed versions 19.0.1.10.0 and 19.0.1.9.4 x5, two rebuilt assets per site, no new service or upgrade errors | five sites HTTP 200 (template internal, public 404), run pbrel-20261129-010605-83432
```

### Live UI proof

The original release reached the three sign-in pages. After the owner signed in, the [live walkthroughs](#signed-in-live-walkthroughs) above verified the revised flow on all three sites.

## Open questions for the owner

The following are product feedback for a later revision.

- When someone chooses Add new employees, should rows with no match start marked for new-hire approval?
- Updates has no lesson yet. Would you like one?
- The real sheet and approval names can wrap differently from the prototype. Is there a particular example you would like us to tune?
