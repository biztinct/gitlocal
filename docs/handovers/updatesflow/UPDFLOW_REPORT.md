# People › Updates flow

## Build and release status

The design pack is on branch `updflow` at `f5ce56a7e`, based on `62368fcdc`. The starting versions are `19.0.1.9.0` for Updates and `19.0.1.9.3` for Add employee. Release and live proof are pending.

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

## Open questions for the owner

- When someone chooses Add new employees, should rows with no match start marked for new-hire approval?
- Updates has no lesson yet. Would you like one?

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
