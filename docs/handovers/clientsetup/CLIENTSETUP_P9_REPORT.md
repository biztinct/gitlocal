# P9 · Compare past data

## Plan and feasibility

Compare a file for one selected area at a time. Let the main contact match columns, preview the comparisons, decide each reason once, then sign the selected area. Preserve a separate version for generated cases. Changes in the file or the applicable rule invalidate the corresponding signature. Keep files private to the plan, with no postings to payroll, attendance, expenses or approvals.

Start with attendance and roster. The attendance engine can calculate paid hours from the actual punch pair and shift boundaries. The week pattern can supply the planned shift for a date. Time off can check whether leave with no balance is allowed. Expenses can compare payment method or the yearly limit decision. The approval preview can check a routing decision for a known process and amount. Reject unsupported or ambiguous matches instead of counting them as equal.

Payroll comes last. The existing calendar preview can compare actual payment dates and cut-offs for the supplied month against the selected scheme, including holidays. A date comparison cannot establish that net pay is correct. Full pay comparison would also require the employee’s historical contract, balances, hours, allowances, tax inputs and a calculation that does not post anything. Verify a suitable calculation path before promising a payslip comparison. Label the measure explicitly and report any remaining limits.

Test malformed and ambiguous files, repeated imports, company and client isolation, the live lock, grouping, unchanged samples, changed inputs, switching modes, signing, translations and both widths.

## What was built

Module `pb_client_setup` 19.0.8.0.0. Ledger CS34 and CS35.

The main contact opens **Check → Their past data**, selects an area and chooses **Upload last month's file**. Choose one column per item and click **Compare**. A sample and total are shown for each group of differences. One unchanged example appears if available. **New result is right** accepts the group. **Change the set-up** goes back to the related question and reopens the area. A sheet with only matching results can be signed immediately. A missing file, invalid row or unconfirmed mapping cannot be signed.

The contacts page and ordinary staff accounts do not grant access to these records. The main contact can upload for their own plan. The existing authorized review role can read comparisons. The server checks the actor before using private records, repeats the live and revision checks and rejects a different area or stale form. A new upload invalidates older generated approval for that area. Results are recomputed from the relevant saved rules and the chosen columns. The file itself is not attached or sent to PayAI. Parsed cells are stored privately while choosing columns. After matching, only the selected columns are kept. Users should use invented names.

### Scope of comparison

| Area | What is compared | Limits |
|---|---|---|
| Attendance | Paid hours from the existing punch calculation using shift, category, lateness and breaks | Assumes normal shift finish. No split attendance or early departure. Requires one active policy and a known shift. |
| Roster | Week pattern and date against the previous shift | Uses the pattern without individual overrides. |
| Time off | Whether the type requires a balance or allows early use | Does not calculate a person's remaining entitlement. |
| Expenses | Previous yes or no for a claim above the yearly limit | No receipt review or individual claim posting. |
| Approvals | Steps returned by the published workflow preview for an amount | Requires the saved question and previous step names in order. No actual request is created. |
| Payroll | Previous pay date against the selected scheme and month | Calendar only. No net pay or tax comparison. No historical payslip replay has been verified. |

## Tests

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-p9-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p9all.log'
```

Focused runs used the same command with the indicated selectors and matching log names.

| Run | Selector | Result |
|---|---|---|
| p9first | /pb_client_setup:TestDocument.test_past_match_sign_and_change | Passed. T15, T18 and T20. Changed and matching rows, recheck, signing, bad columns, wrong person and live lock. |
| p9eng | /pb_client_setup:TestReview.test_t6_published_route_walks_two_amounts,/pb_client_setup:TestReview.test_pay_calendar_preserves_the_selected_scheme,/pb_client_setup:TestReview.test_week_and_staff_assignment,/pb_client_setup:TestDocument.test_past_match_sign_and_change,/pb_client_setup:TestDocument.test_past_excel_validation | Five passed. Added regression for replacing generated evidence. Checked the saved route, week, payroll date, Excel cells, formula rejection, duplicate headings, size and malformed archive. |
| p9all | /pb_client_setup | 66 passed. A new test tried to activate Study break without specifying how to pay it. Leave set-up correctly refused. The revised test creates the inactive type, chooses unpaid in the existing leave service, then activates and compares it. The product guard is unchanged. |
| p9all2 | /pb_client_setup | All 67 passed, zero errors. Same command with p9all2.log. |
| p9all3 | /pb_client_setup | 67 passed after adding the translated result and stable signature regression. Same command with p9all3.log. |

No pre-existing assertion failures observed. T14 also uses the real calculation for a night shift with a break and a change in rule between nine and ten minutes late. T17 checks continued translation coverage. Both additional catalogues have 2,118 unique entries with no blank translations. XML and Python parsing passed.

## Background Chrome

The main contact opened all six areas on the private copy for Daisy Hill Training. The first pass used an invalid file, then a CSV with the columns reversed. Mapped the same column twice, then corrected it. Two samples with the same difference appeared as one reason with a count of two. The third showed Same. Change the set-up opened Answers. On returning to Expenses the client accepted the new result and signed. No console errors. The first pass exposed a stale Ready to go live message after replacing generated checks. Added the regression above.

## Comparison and deviations

Viewed the approved Attendance sample beside the real Expenses comparison in background Chrome. The product shows the company name, stage, Requirements, language and sign-out controls. It omits the demo switcher, demo hint, menu badge and explanatory footer. The selected view and area are filled purple. Ticks and Check again show area status instead of a separate signed count. The product has a real file picker below the chips, column matching and an explanation with a worked example. The prototype has an upload link and sample totals. Three tiles span the row and the sign control is on its own line. The white rows have separators instead of a peach fill. Two decisions share a row on desktop. The Same row has no action. Phone rows show individual field labels. The comparison uses actual counts, reasons and filenames.

The UI accepts one sheet with at most 500 examples, 30 columns and a 2 MiB upload. Files with formulas are refused. Use dates as shown in the on-screen examples. A new comparison replaces the previous one. Matching compares one defined measure per area as listed above. Only the Expenses comparison ran from upload to signature in Chrome. The other five screens were opened and the underlying functions have separate automated coverage. Full historical payroll reconstruction, multiple punch pairs, custom approval facts and individual entitlement calculations remain outside this comparison.

## Guided Studio section 10

| Items | Assessment |
|---|---|
| 1–5 | Shared stage, area chips, totals, column choices, source values and inline decisions. |
| 6 | Explicit file choice, mapping, group decision and signature. |
| 7 | Partial. The six comparisons are limited to the measures above. |
| 8 | Current plan, user, area, revision and launch checks at each write. |
| 9–10 | Shared tokens, empty state, error recovery, desktop and phone cards. |
| 11 | Translated controls and examples. User data remains as supplied. |
| 12 | Automated checks, isolated browser and side-by-side comparison. |

## Final verification and release

Repeated at 1440 × 900 and 390 × 900. Page widths matched both viewports and the lowest sampled contrast was 4.76 to 1. A replacement file cleared the Expenses tick and Ready to go live. The other five stayed signed. Duplicate mapping returned Choose a different column for each heading. Rejection returned to the topic and signature restored readiness only after accepting the new result. An intermediate walk found English comparison labels after changing language. Fixed product labels separately from evidence. The final walk showed Có / Không / Hạn mức năm, Ya / Tidak / Batas tahunan and Yes / No / Yearly limit with the same signed decision. No console messages. Screenshots removed after comparison.

Ready for the next scheduled combined release. No shared service change. All five database versions and content still need live verification.
