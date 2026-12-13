# P2 · Plan and client welcome

## Plan

Build one engagement per company and a plan that a platform administrator can trim and assign. Keep each removed question and its earlier answer. Read the question catalogue through a loader so test fixtures can exercise the plan before the full catalogue ships. Show the client only their assigned topics and question counts. Use restricted sign-in, a menu-free welcome page and a separate administrator handover at launch as approved in CS15. Check the boundary on the server, including direct links and model permissions, before enabling invitations. Verify both administrator and client views in Chrome.

## Dependencies

The owner approved all 352 questions in CS18. P2 can exercise the loader and assignment rules with invented test fixtures. P3 can use the approved questions and must implement the two help controls in all product languages.

## Implementation and checks

The administrator can select topics, leave questions out, put them back, add contacts, select a main contact and assign topics to people or an analyst. The preview opens the same welcome template used by the signed-in client. The invitations use the existing password setup and email queue. Existing staff sign-ins cannot be converted into client accounts. A company already live can read a saved plan. The administrator cannot change it or invite more people from this flow.

The private server test database was `cs_onboard_zr`. Mail delivery and scheduled jobs were disabled. The ten module tests passed with zero failures and zero errors. Earlier development runs exposed test logins using a noninteractive helper and an inactive administrator fixture. The final tests use the ordinary browser sign-in form and a dedicated active test administrator. The new module had no pre-existing tests or failures.

```sh
/usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr '--db-filter=^cs_onboard_zr$' --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p2release.log
```

T1 passed for leaving out and restoring a plan question and its client count. P3 checks stored answers and P7 checks the Excel file. T2 passed for normal password sign-in, the root, both backend entry points, the customer portal, a Settings link and the administrator preview. All ended on the menu-free welcome page. Separate checks passed for company isolation, contact assignments, permitted reads, refused writes, repeated invitations and keeping existing staff accounts intact. A newly invited person set their password through the signed invitation and reached the welcome page. A normal backend form save was refused and the contact was unchanged. The welcome page switched among English, Vietnamese and Indonesian. T19 checked that each plan question carries both kinds of help.

## Browser walk and deviations

A dedicated Chrome session used separate sign-ins for the administrator and a client. Mira Fern was the main contact. Sol Reed was assigned Payroll and saw just that tile. The administrator preview showed all eight selected topics and no menu inside the preview. The client welcome switched to Vietnamese and Indonesian. Aster Vale was added and assigned Payroll from the screen. Send queued the invitation on the isolated copy. No email was delivered externally. Linden Moss opened the real signed invitation, chose a password and landed directly on the welcome page showing just Company and look. In the browser, the root, Settings, both backend addresses, the portal and the administrator plan all returned to that page. The final rerun reported no client console warnings or errors.

The administrator removed and restored a question, selected and deselected Hiring, changed to analyst mode and back, and viewed all questions together. The four Examples and Details choices passed, including both hidden, both visible and the two individual choices. A single question could show both while both top controls indicated a mixture. Switching topics retained both choices and the total. At 390 px the document measured 390 px and the right column moved below the stage. A separate topic with 300 invented questions showed 40 at a time. Next and Previous returned the same first question. The browser walk caught a select control that did not save and an inaccessible pressed state. Both were corrected and retested. Cold website routing initially returned a permission error for the portal. Moving the redirect ahead of website language lookup fixed it without granting website access.

The approved prototype and the product were open together in Chrome. The administrator retains the product's navigation, top bar, typography and neutral-clone banner. The main area and 300 px side card use the product's guided studio tokens. The bank adds connected systems and the approval routes to the original ten tiles. Question and owner counts come from the plan. The real screen has contact assignment, an invitation action, a live-company lock and a page selector for long lists. The welcome page uses the shared icon font and has a language switch and sign-out. The administrator preview has neither account action. Spreadsheet actions show their availability until P7. Start is waiting for the P3 answers screen.

## Guided Studio review

Items 1–3 and 5–7 follow the approved Plan variation. It has an area grid, a question list and a live plan summary. An administrator can return to any area, and individual changes save on the server. The welcome screen presents the three client steps. Item 4 uses selection tiles with three fixed areas. Item 8 locks an existing live company and explains why. Item 9 covers empty topics, loading, retry, a large plan and a one-column phone layout. Items 10–11 reuse the product shell and icons and supply both translation catalogues. Item 12 uses separate test accounts and checks server access as well as visible controls.

## Ledger

CS19 records the owner’s approval for p0clone test accounts and independent Chrome testing.

## Release

`pb_client_setup` 19.0.1.0.0 is installed on the private server clone. Commit `06f3dc911` is on 19.1. On Sunday 13 December the owner authorised a combined release with the leave approval changes. Release `pbrel-20261213-073602-12039` at `271d6f6ef` returned OK at 6:43 pm Sydney. A separate read-back confirmed version 19.0.1.0.0 installed on payobook, payobook_template, p0clone, rize and sudima. All 20 shipped module files matched the repository by SHA-256. The signed-in Chrome checks above were run on the private server clone.

On Monday 14 December the released administrator action was checked independently on p0clone.payobook.com. An isolated headless Chrome MCP session signed in with a dedicated test administrator and confirmed the live company with no prior plan displayed the read-only message. At both 1440 px and 390 px the document matched the viewport width and no plan editing controls appeared. The browser signed out and closed. The temporary accounts were disabled. The interactive sign-in form was filled and clicked through Chrome MCP. Earlier attempts to submit the form by setting fields from JavaScript did not sign in.
