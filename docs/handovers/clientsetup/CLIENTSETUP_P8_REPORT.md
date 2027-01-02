# P8 · Check with test cases

## Plan

Start with late-arrival edges and a dry run of the published approval path. Generate plain examples for the other enabled areas from reviewed values and existing engines. Show a gap when no rule was supplied. Use the client shell and existing server fence. Keep decisions per area and per version of the answers and rules. Only the main contact can sign off. A rejection takes them to the relevant question and reopens that area. A changed rule must be checked again.

Show the administrator the current state and a handover to Settings when every applicable area is signed. Keep the existing launch checks intact. Test T14–T18, cross-company access, wrong signatory, stale sign-off, added cases, both languages in addition to English and all six area chips in background Chrome.

## What was built

**Check** is on the main contact’s welcome page and Requirements. **Start the checks** opens a read-only version after the administrator has applied the reviewed settings. Only the current main contact can decide. The server checks company, plan, user, launch status, area and a revision for every submission. The private decision history has no general read or write permission. Its signature includes the current contact, answer revisions, review outcomes and actual case results in English. Changing the display language keeps the same decision set.

Generated cases use the late policy and punch calculation, week pattern across January and February, pay and cut-off date preview for three months including February in a leap year, leave type, claim payment method and limit, and the published approval preview below and above the amount boundary. Missing rules appear as questions. Nothing posts a real shift, payment, claim or approval. The main contact can request more examples if the saved rule supplies more cases. Sign off requires a decision on every line. Not right reopens Answers. A changed result requires fresh decisions.

The platform administrator gets a link to Settings after signing. The existing Go live step and its existing checks remain in place. An invited main contact must sign the applicable areas before a new company can launch. Account conversion remains a separate handover.

## Private tests

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-p8-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p8all.log'
```

The same command with the indicated test selector and log name ran the focused tests.

| Log | Selector | Result |
|---|---|---|
| p8first | /pb_client_setup:TestDocument.test_t14_t15_cases | Passed. T14 band edges and T15 decisions, stale submission, all six signatures, restricted colleague and rejection. |
| p8eng | /pb_client_setup:TestReview.test_t6_published_route_walks_two_amounts,/pb_client_setup:TestReview.test_pay_calendar_preserves_the_selected_scheme | Both passed. Verified a different approval path above the limit, actual requests in the isolated transaction and three monthly payroll results. |
| p8all | /pb_client_setup | 63 passed. Includes week pattern, launch guard and translated signatures. No pre-existing test failures observed. |
| p8screen | /pb_client_setup:TestDocument.test_t14_t15_cases | Passed after repositioning the sign control, matching the prototype labels and adding its introductory sentence. |

## Background Chrome

Daisy Hill Training, main contact Lake Dew. Tested at 1440 × 900 and 390 × 900. Rejected Attendance, opened Answers, returned to Check, accepted and signed each of the six areas. Verified missing-rule cases and a populated Expenses area. Reopened Expenses, generated five more cases and decided all seven. Signed again. Switched to Vietnamese, Indonesian and English without losing signatures. No client console warnings or errors. The platform administrator had read-only decisions. Settings opened from Ready to go live and still showed two needed items. No activation attempted. Existing staff manifest icon warning.

The first narrow view had white text on a pale selected button. Corrected it and repeated both widths. Minimum measured text contrast was 4.76 to 1. Both pages matched viewport width. Phone rows become cards with visible outcome and rule labels.

## Deviations and side-by-side review

Chrome comparison used the prototype's four attendance samples and the product's seven expense rows. The product has the actual company, stage, language, Requirements and sign-out controls. No demo navigation, hints to the designer, sample totals, menu badge or explanatory footer. The active selection is solid purple. Area ticks and a recheck label replace the separate signed counter. The action for more cases aligns right. Tiles share the width and the sign control sits above the table on a separate line. Rows are white with dividers instead of orange. Decision buttons remain visible after a choice so the client can correct it. Phone layout wraps the controls and stacks the cells.

Past data follows in P9. Generating more is disabled without further rule examples. It resets the decisions for that area. Late examples use the first shift of a single active policy. Roster uses the saved week. Payroll covers pay dates and cut-offs, not part-month amounts. Leave checks eligibility at zero balance. Claims check payment and yearly limit. Approval examples cover published workflows linked to the review. A missing rule is an explicit gap. The administrator still uses the existing Settings launch screen. No new automatic staff rights.

## Guided Studio section 10

| Items | Assessment |
|---|---|
| 1–5 | Stage, area navigation, totals, rule evidence, decision and sign controls on one page. |
| 6–8 | Server saves each choice, checks revisions and enforces the signatory and launch gates. |
| 9–10 | Shared tokens, buttons, error and gap states, responsive table. |
| 11–12 | Three languages and both browser widths checked. Limitations above. |

## Release

Module `pb_client_setup` 19.0.7.0.0. Ledger CS33.

For the next scheduled release. Five-database live verification remains outstanding.
