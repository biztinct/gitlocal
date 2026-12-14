# P4 · Into the system

## Plan

Open the review from Client set-up and give the assigned analyst access to the same review. Show the actual company’s current answers, supporting source, destination, skipped topics, questions and to-do list. Preserve the private boundary on earlier answers. Require administrator review for full-block overtime. Use the existing settings screens and their save methods, with separate transactions inside the update for each setting, a retry check, and a record of who supplied each value.

Test access, stale reviews, repeat updates, partial failure, drafts, approval and go-live restrictions, the Excel download and T3–T7, T17 and T18. On the isolated copy compare the real page with the prototype at desktop and phone widths. Check the saved result from the administrator’s own screen.

## Administrator workflow

Open **Client set-up → Into the system** as a platform administrator. The assigned analyst can also open the review from Answers in analyst mode. Only a platform administrator can change this page. The same person must have the rights needed on each destination screen. Company details require the company selected at sign-in to match the one in the top bar.

1. Read the proposed changes and their sources. **Open it** opens the product screen in another tab.
2. Use **Check the draft**, then **Accept**, **Edit** or **Reject**. Accepting a draft only puts it on the list of changes. The original answer stays intact.
3. Use **Update N settings** to apply those changes. A problem on one row leaves that change undone and shows a reason. Reopen the draft to correct it. **Waiting for approval** opens the related request.
4. Check the saved result through the destination link. Change a to-do status or use **Download as Excel**. The exported workbook keeps text as text, including words beginning with an equals sign.

## Implementation

The module is `pb_client_setup` 19.0.3.0.1. It uses the existing `biz_access` module, verified installed on all five databases. No other module changed. There are 32 explicit form mappings and a common handler for the 65 named approval routes. An individual route must be connected, company-wide, unique and editable in Approvals. Existing drafts, specialised leave paths, shared routes and publication checks keep their protections. No warning is confirmed on someone's behalf.

Each decision belongs to a revision of an answer. A transaction locks the plan, checks the list the administrator saw and uses a separate savepoint for each setting. The result and source are saved together. A repeat click, resubmission of an unchanged answer or delayed access request cannot apply a second copy. Launch serializes with these changes. The service reads the current answer only. Files and earlier answers retained for a sender do not enter a colleague's review.

## Checks on the isolated copy

The clone is `cs_onboard_zr`. Email, external network access and scheduled jobs were disabled. The normal shared service was left running.

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-p4-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p4final.log'
```

The first focused run exposed a company mismatch. The first full run exposed an invalid search in a new test for a calculated approval reference. The revised test opens the record returned by the approval service. Both were new issues. No pre-existing module test failed. The focused run after those fixes passed 11 of 11 tests. The first complete run above passed 34 of 34, including two shift breaks and a night premium.

| Case | Evidence |
|---|---|
| T2 | Direct links to the review and workbook sent a restricted client to the welcome page. The service refused the client too. |
| T3, T16 | Three shifts including an overnight one survived repeat submission without duplication. Settings returned the saved shift sentence and author. A bad shift rolled back the whole shift list while a valid phone number saved. |
| T4, T5 | Free-text pay day stayed a draft. A skipped topic appeared below the table and did not create a setting. |
| T6 | Published a two-person approval path on the seeded generic request. Real requests for 500 and 501 reached one and two approvers respectively. Each was decided through the inbox. |
| T7 | Accepted full blocks still left the rule unchanged until Update. The dated rule then counted 30 of 44 extra minutes. The receipt threshold from a document needs the requirements phase. |
| T17 | Both catalogues have 1,159 distinct entries and no blank translations. The test reads localised setting, link and source text. |
| T18 | The browser explained the live lock and disabled Update, draft decisions and task status. The server rejected writes and a delayed role approval. |
| Further checks | A working week was assigned to an employee. Previously shown lists went stale after another save. The Roles service returned a real request and a second click kept the same request. |

The next run used the command above with the final argument changed to `--logfile=/tmp/cs-zr-onboard/p4dates.log`. All 35 tests passed with no failures or errors. The additional checks cover the missing clock policy, minimum overtime, holiday pay, the required start date and weekly and annual limits.

The final run used the same command with `--logfile=/tmp/cs-zr-onboard/p4calendar.log`. All 36 tests passed with zero errors. The additional test creates a blank monthly draft, sets the cut-off to the 21st, chooses an extra pay run for late changes, sets pay day to the last working day and reads all three choices back from the same calendar.

## Browser and prototype comparison

The private Chrome session used synthetic companies, staff, a training note, day and overnight shifts and a custom pay day. The normal sign-in page offered English, Vietnamese and Indonesian. Desktop at 1440 and phone at 390 pixels showed the review in each language. The visible content fitted the available 1380 and 330 pixels respectively. The empty company showed zero counts, both empty tables and a disabled action. The 600-answer company showed 40 settings, then 80 after **Show more settings**. A repeated server measurement of that plan used 26 queries after batching the labels and destinations. The initial browser request had used 619 including request overhead.

Chrome opened the review from Plan, opened and closed a draft, added and removed an edit row, changed a phone number, accepted that draft, rejected a city, cycled all three task statuses, downloaded the workbook, applied the number and shifts together, and reopened the review. The workbook returned HTTP 200 and a ZIP signature. This review uses an authenticated, non-cacheable download route for the normal download link. The existing Updates desk returns workbook bytes through a model call. The saved phone number 555 0194 appeared under **Your company** in the new tab. Planned persisted after reload. The invalid pay day showed its explanation. Reload recovered. The open question and skipped summary were visible. No application error appeared in the browser console. The existing brand icon size warning also appeared on Plan. Clone asset generation retried concurrent writes during warm-up.

Chrome required a start date for **Missing clock times** and accepted 12 January 2027. The company, late rule and approval links opened their respective screens in separate tabs. Minimum measured caption contrast was 4.76 to 1. The primary button measured 6.84 to 1 at rest and 8.75 to 1 on hover and keyboard focus, with a two-pixel outline. Extra room at the foot of the page lets a phone user scroll the last row clear of the help bubble.

The first pay link went to a new configuration. After the correction Chrome opened **Cloud Lake Monthly**, the existing draft, in Pay rules with no console error. Choose **Calendar** there. The test administrator also needed Formula Manager access to create a draft. With no visible draft or several, the link reads **Payroll › Set up pay**. The update needs one draft and the usual write permission. Screenshots from these checks were removed.

The side-by-side comparison in Chrome used the approved stage four and the populated clone. The real page has the shared product navigation, help bubble, sticky company bar and the private copy's test banner. The prototype has a presentation frame, explanatory heading and sample tabs. The real content is slightly wider and the cards and table headings are taller. The product uses studio colours, underlined destination links, higher contrast captions and status dots. The actual company, counts, names, locations, source lines and decisions replace the sample ones. Shift details wrap to separate lines. Questions without a short setting title take more room. The review adds inline draft controls, real errors, rejected and pending statuses, a collapsed question list and an empty state. The phone stacks each row and moves the action below two pairs of counters. The existing welcome tour may appear on first sign-in. Parts of that separate tour remained in English on the Indonesian sign-in. Its module is unchanged.

## Deviations and remaining work

- Of 188 phase questions, 97 have a direct or conditional save path, two go to the to-do list and 89 require administrator action. The latter include apex changes, answers covering several controls without enough scope to apply them safely, imports, policy choices and settings without a suitable screen service. These show **Needs you**. Some open the parent settings page. Only the supported subset can be applied with the button.
- A case asking for the fifth or tenth of the following month cannot use the current fixed-day choice. Changing it to the last working day requires an explicit edit.
- The disabled **Start the checks** action awaits P8. The form review precedes hand-entered and extracted requirements. The source of a step reflects the last successful operation on that step, as in the existing Settings service.
- The roster planner must still check minimum rest and consecutive days. The language to-do explains how to choose each user's language. No missing product feature was added.

## Guided Studio §10

| Items | Score and reason |
|---|---|
| 1–5 | Outside this screen. The approved fourth stage uses a wide review with no rail or side cards. |
| 6 | Partial. Decisions and task statuses persist. An unaccepted edit is temporary. |
| 7 | Partial. The main action and review links work for supported settings. Some manual destinations open at the parent level. |
| 8 | Pass. The live review is locked with the next action explained. |
| 9–10 | Pass for empty, populated, validation and narrow states, shared tokens, icons and one primary action per bar. |
| 11 | The review is translated in three languages. Client text is shown as supplied. |
| 12 | Partial. The review was exercised in Chrome. Individual destination screens still need coverage beyond the representative paths described above. |

## Ledger and release

CS21–CS25 cover the company check, pay month, pending roles and conditional approval. The previous combined release already ran on Monday 14 December. This phase has not been deployed to the five active databases.
