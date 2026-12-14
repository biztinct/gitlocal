# P3 · Answers

## Plan

Load the owner-approved questions for Workspace, Company, Workforce, Time off, Pay day and Approvals. Each question carries its own sample answer and plain explanation in English, Vietnamese and Indonesian. Reuse the plan’s topic assignments and omitted questions to determine what each person can answer. Save answers separately from their settings so removing a question preserves the original answer.

Build the six answer shapes in the guided studio. Keep Examples and Details independent above the list and below each question. Support an analyst filling in the same plan, a question passed to one colleague, a question to talk through, and marking a question as not relevant. Reuse the product’s existing calculation and file-handling parts where the approved design calls for them. Use manual confirmation for a person’s own words until the PayAI phase.

Test saved and restored answers, all four help choices, other people’s questions, free-text pay day, overnight shifts, approval steps and the three interface languages. Walk the complete answers screen and signing in through the welcome page on the private server copy. Compare desktop and phone layouts with the approved prototype before marking the phase ready.

## Private copy progress, 14 December

The private copy has 188 approved questions for this phase. The example plan exposed 176 questions to the main contact after applying its topic choices and installed approval processes. Each question has separate example and explanation controls. The first Chrome walk covered all four combinations, one local override, the mixed global checkbox, a manually edited answer with its original quote, saving across reload, skipping and putting the question back. The page and viewport were both 1440 pixels wide on desktop and 390 pixels wide on the phone check. These were isolated headless Chrome MCP sessions. No owner sign-in or visible window was needed.

Chrome also switched the first workspace question from English to Vietnamese and then Indonesian using the language selector. Both translated headings appeared and the page declared the selected language.

The first full-stack browser save found that an unanswered question omitted its zero revision from the rendered page. The fix renders the revision as text, and an HTTP regression test signs in through the actual password form and saves a first answer. The original words, edited summary and skipped answer all survived reloads on the rerun. An initial test helper attempted noninteractive sign-in, which the client account correctly refused. The test now signs in through the form.

The isolated module suite ran with 22 tests, 0 failures and 0 errors on 14 December at 02:20 Sydney, including the whole-catalogue language and stylesheet compilation regressions. The private copy needed its installed dependencies brought up to the released versions before the suite could run. The command for this run, on the test server, was:

```sh
sudo systemd-run --quiet --collect --wait --unit=cs-zr-p2-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1250M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr '--db-filter=^cs_onboard_zr$' --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p3review.log
```

The referral tests cover creating a restricted colleague sign-in, queuing a single-question invitation, welcoming the colleague with one question, and preventing the colleague from opening an unrelated question. The first draft permitted only a blank question to be passed on. The owner subsequently chose to keep earlier answers and files private, recorded in ledger entry CS20. Chrome also invited a new invented colleague, opened the real queued invitation, set a password and signed in. Both the main question rail and the complete question list contained exactly the single assigned question. The private test service blocks outgoing email.

## Prototype comparison on the private copy

Headless Chrome opened the approved Answers prototype and the private shift editor at the same desktop width. Both showed the global help controls above the question list, the question’s two help controls, editable day and night times, the answer summary and the worked example. The product uses the existing studio fonts, borders and buttons. The real topic rail groups the questions in this plan and gives counts. The prototype has five sample shortcuts with icons. The product shows the signed-in company, language selector, save status and sign-out. The prototype also has presentation tabs and notes around its sample screen.

On desktop, the first draft put each shift in a separate card, stretched the add button across the page and exposed the browser’s file picker as a second control. The revision groups the rows in one card and shows a compact add button and a single upload link. On a phone, the first draft clipped the time display and the language selector used several rows. The second 390-pixel screenshot showed complete AM and PM times and the language controls on one row. The topic rail still scrolls horizontally on the phone. The product retains explicit field labels and a button to accept the starter shifts. Its first two rows are taller than the prototype. The prototype shows seeded summaries and paid hours. The product initially asks for the client’s own shift and lateness rule, and it shows their real results once supplied. Remaining visual differences include the placement of the upload action and Back/Next and the worked example’s plain text. The real topic headings use the existing product icons. Test screenshots were removed.

Across the interactive walks Chrome added and removed a shift, changed a late rule, and showed 7.5 paid hours for a 12-minute late arrival with a 30-minute deduction on an eight-paid-hour shift. It saved and reloaded a custom payday and added manager and named-role approval steps. The file editor accepted an invented training note through the ordinary file input. The colleague chooser opened and cancelled. There were no warning or error messages in the console at the final file and colleague check.

### Remaining visual differences by editor

On desktop and phone Chrome rendered all six editor shapes. The comparison used the five sample topics in the prototype. The file-only question uses the attachment control from its free-text topic. The real time fields use the browser’s local time format. Shift inputs have explicit labels. Arrival rules use the real employee categories and wrap onto another line on a phone. Pay day shows radio tiles and keeps custom wording in an editable text box. Approvals list the other assigned request types alongside saved status and an action to open their steps. One request is edited at a time so its question, saved version, help, attachments and assignment stay together. The prototype places the step control on every row. The free-text editor in P3 asks the person to confirm or edit what they wrote. It shows their exact source words. PayAI splitting their text into rules and matching other topics belongs to P6. The file editor displays the attached filename. P5 provides the shared document collection. The prototype’s surrounding presentation notes are absent from the product.

One comparison showed a red stylesheet warning and a fallback to older styles. The server’s compiler rejected the mixed units in the question-list width. The revised width and maximum width compile directly, and the suite now tests compilation with the server’s own compiler. Another check found that small topic counts on the canvas had 4.37:1 text contrast. The revised rail uses the studio’s stronger text token. In the repeat walk across six editors at 1440 and 390 pixels the final minimum measured text contrast was 4.76:1 on Pay day. The Next action measured 6.84:1 at rest and 8.75:1 on hover and keyboard focus, with a visible two-pixel outline. All 12 editor and viewport combinations met the contrast target and fit the viewport.

## Language coverage at this checkpoint

All 188 phase questions have English, Vietnamese and Indonesian text for the question, example and plain explanation. The 87 structured field descriptions use 293 distinct labels. Each translation preserves the original field order. Both translation catalogues contain 983 entries, including earlier plan and welcome screens. Checks covered every shipped question, the source reference for each translated field, placeholder names and the number and order of field labels. A read-only query against the installed private database confirmed all 188 records had the question, example and explanation in each additional language and all 87 structured descriptions had both translations. The interactive catalogue lists only questions the reader can open. Its local example and detail switches stay in sync with the question editor and the global mixed checkboxes.

A repeat run on the populated private copy exposed a test that expected the sample payday to have no previous answer. The HTTP test now creates a new training question of its own and checks its first save. Another repeat identified obsolete field descriptions left by an earlier private draft. The catalogue now clears unused field descriptions explicitly on upgrade.

## Numbered checks and Guided Studio review

| Cases | Result in Answers |
|---|---|
| T1, T2 | Omission and restoration retain earlier data. Restricted sign-in, scoped URLs and single-question invitations are covered. Excel omission is checked in P7. |
| T3–T6 | The editor saves three shifts including an overnight shift, a custom pay day, a skipped answer and ordered approval steps. Applying settings, reconciling skipped rows and publishing approval routes belong to P4. |
| T17, T19 | All 188 questions have both kinds of help in three languages. Chrome exercised both global switches independently, local overrides, a mixed state, navigating questions and the complete question list. |
| T18 | The Answers service rejects changes on a live tenant. The Update settings button is checked in P4. |

| Guided Studio §10 | Result for this phase |
|---|---|
| 1, 7 | Outside this screen. Answers is stage two in the approved five-stage journey. The final review belongs to Check. |
| 2, 3, 4 | Pass. Topic counts and question status come from saved data. Each heading is a question. Choice tiles identify the usual answer where one is supplied. |
| 5 | Partial. The rail shows progress, the side card summarises answers and its worked attendance example uses the real calculation. The prototype places the readiness checklist elsewhere. |
| 6 | Pass. Autosave, reload, navigation and restoring a skipped answer were exercised. |
| 8 | Partial. Live answers are read-only on the same screen. The final handover belongs to the Check phase. |
| 9, 10 | The desktop and phone walks covered blank and populated states, saving, validation, shared tokens, icons and keyboard focus. The retry control remains available when a save fails. |
| 11, 12 | The six editor shapes and translated question help were checked in the isolated browser. The full programme journey and production check remain open. |

## Sharing an answered question (CS20 and T20)

The colleague receives the question, example and explanation. Their editor starts empty. The sender can expand “Your earlier answer and files” to see the earlier summary and filenames. Earlier files stay on their original private record, with their own authorship and stored content. Later answers, totals, calculations and lists read the current response. The single-question invitation includes the question and its link.

The version for this release is `pb_client_setup` 19.0.2.0.1. The privacy suite uses the same exact server command recorded above, changing the final log argument to `--logfile=/tmp/cs-zr-onboard/p3privacy.log`. The database and private addons and storage paths are unchanged.


The first 22-test upgrade run caught one new error. The database still saw its old answer as current while inserting the blank one. The corrected change flushes the archive flag in the same locked transaction before creating the new answer. The privacy check also confirms a recipient cannot read the old attachment, an old save cannot overwrite the new answer, and the invitation contains no earlier text or files.

An isolated Chrome session entered a sample answer, uploaded an invented payslip, and sent the question. The sender expanded the earlier answer and saw both its text and filename. A separate sign-in accepted the real single-question invitation. The recipient’s question list had one entry, the editor and file list were empty, and the page contained neither the old text nor the filename, including hidden content. The recipient saved an independent answer and reopened it. These checks passed at 1440 and 390 pixels. The final comparison repeated all six editors against the five prototype topics, including all four help combinations, individual controls, all three languages and keyboard focus. All 12 layouts passed with minimum measured contrast 4.76:1. The duplicate payday label shown on the private copy belonged to an earlier training fixture. It is absent from the shipped question list for that topic. The dedicated Chrome processes closed and the 17 screenshots from this final walk were removed.

The final full-module rerun used the upgraded private database and commit `6b06beec3`. It finished at 08:42 Sydney on 14 December with 22 tests, 0 failures and 0 errors. There were no pre-existing failures in the module suite.

```sh
sudo systemd-run --quiet --collect --wait --unit=cs-zr-p2-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1250M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr '--db-filter=^cs_onboard_zr$' --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p3privacy-final.log
```

## Release state

The owner-authorised combined release `pbrel-20261213-220844-81698` shipped `6b06beec3` in `e4e95d279` at 09:37 Sydney on 14 December. The five upgrades completed without errors. On a separate read-back, payobook, payobook_template, p0clone, rize and sudima each reported 19.0.2.0.1 and 188 questions with a title, example and explanation in all three languages. All 27 tracked module files matched the deployed files by SHA-256. Isolated Chrome visiting the deployed p0clone Answers address while signed out reached the sign-in form. The signed-in write, invitation and display tests above ran on the isolated copy.
