# P5 · Requirements without PayAI

## Plan

Give the client, the assigned analyst and the platform administrator a shared place for documents, pasted conversations, call notes and notepad pages. Keep the restricted account inside the menu-free pages. Keep each colleague's view within their assignment. Show current form answers and hand-entered requirements in a numbered document with sources, filters, revisions and a Word download. Allow the main contact to comment or confirm. Keep reading unavailable until the guarded service in P6.

Test access by direct link and across companies, private handoffs, uploading and opening a file, saving pages, simultaneous edits, preserving numbers, dropping a line, sending questions, confirmation, export, T7 and T9–T12, T17 and the live lock. Check all controls, narrow layouts and a 600-line document in isolated Chrome against the approved prototype.

## What was built

Version 19.0.4.0.0 of `pb_client_setup` uses the existing guided studio shell and the Document studio page editor. Document studio 19.0.1.5.1 is already installed on all five databases. Only Client set-up changed.

Open **Requirements** on the plan, welcome page or Answers. The main contact, assigned analyst in analyst mode and platform administrator can see the full collection. A colleague sees their own uploads, messages and written requirements plus the current answers in their assignment. A single referral adds no access to the accompanying area or the sender's earlier answer. Access is checked again on file retrieval, Word download, posting, editing and sending. The three private tables deliberately have no generic model access. The loader reports this as a warning. Restricted accounts use the authenticated application routes only.

In **Collect**, choose **Files → Add files** or drop files on the page. Each file has a 10 MB limit. Open a chat, enter a name, choose a date and paste text or add a screenshot. The conversation types are records. The first three are Zalo, WhatsApp and Email. In **Call notes** or **Notepad**, type on a blank page, add pictures or choose **+ New page**. A stale save keeps the local words on screen and asks the writer to copy them before reopening.

In **Requirements document**, press a source tag for the words behind a line. Pick a topic to include an empty area. **+ Add a requirement** takes the statement, area, source and who needs to act. A handwritten line has no automatic permission to change settings. It goes to the administrator, the questions list or the to-do list. A receipt threshold is a to-do. A task marked Planned in **Into the system** keeps that status. An edit keeps the original statement as its source. Dropping a line preserves the record and its history. Form lines follow the answer and are changed in the form.

An administrator or assigned analyst can send one question, all outstanding questions, or the document to the main contact. Only the main contact can confirm. A later comment reopens a confirmed version. A different document needs fresh confirmation. Outgoing messages use a sign-in link without the collected material. The Word file contains the visible statements, sources, outcomes and comments. It is generated from text nodes, with no embedded remote content.

## Automated checks

The first six focused tests exposed three errors from a translation parameter named like the translation function's first argument. All six passed after correction. The first page test returned success but the asset log reported a missing editor script while that script was being added. The next run included it. The first full run passed 43 of 43. The separate route check then passed for all configured chat types. No pre-existing module failure was seen.

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-p5-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p5all2.log'
```

The same command was used with the log name and test selector changed as follows.

| Log | Selector |
|---|---|
| p5doc1.log, p5doc2.log | /pb_client_setup:TestDocument |
| p5web1.log, p5web2.log | /pb_client_setup:TestClientWelcome.test_t2_document_and_sources |
| p5all1.log | /pb_client_setup |

| Case | Check |
|---|---|
| T2, T20 | A second person and a different company cannot retrieve the file. A referral shows no earlier words or filenames. The restricted session sees no staff links in either view. |
| T7 | Added a receipt limit to the to-do list. Changed its status and checked that dropping the line removed the task from review. |
| T9 | Changing a statement preserves its original quote and number. Stale edits are refused. Re-reading by PayAI comes in P6. |
| T10 | Sent a question, blocked sending it twice, sent the document, confirmed in another language and reopened it with a comment. Clash detection comes in P6. |
| T11 | Compared the source and outcome counts and combined the two filters in Chrome. |
| T12 | Generated and parsed a Word document with 600 distinct numbers and special characters in the text. |
| T17, T18 | Translated UI and document labels. After launch both a new note and a new requirement were refused. |
| Additional | Checked upload limits, file signatures, markup cleaning, private picture references, chronological messages, a fourth conversation type and concurrent saves. |

## Browser checks

The private service used the isolated training company and restricted account. Outbound connections, delivery and scheduled jobs remained disabled. The first note failed to save in Chrome because the template omitted a zero page number. Both the template and the browser now supply that value. After correction the editor reopened **Meeting on Friday**. The file link returned the uploaded PDF with HTTP 200 and no-store. A direct staff review link returned the welcome page. The document download returned HTTP 200 and the Word media type.

Chrome added messages from Zalo, WhatsApp and Email, inserted an earlier dated message, uploaded a screenshot, created two call pages, used Bold, Heading and List, inserted a picture and reopened the first call with the picture intact. It added a question, a receipt task and a note, expanded and closed the source, changed the note, checked its original text and dropped the note. Filtering Zalo and Question returned just the Friday question. Zalo and Setting produced the empty state. A single question and the remaining questions were sent separately on the isolated copy. The main contact commented and confirmed. The first English-only assertion overlapped the language check on the same account. The confirmation was visible in Vietnamese and Indonesian and recorded in the private history.

The revised view was checked with 15 requirements at 1440 and 390 pixels. English confirmation persisted. The phone had 366 pixels for the main content with no overflow. The topic list scrolled horizontally to the eighth section. The 600-line training document loaded in 1.69 seconds. Moving through 25 scroll positions took 431 ms, with a longest frame of 66 ms. The final area jump opened **Who approves what**. The browser defers layout and painting off screen, while receiving the whole document for instant filtering. Minimum measured text contrast was 4.76 to 1. The chat action measured 6.84 to 1 at rest and 8.75 to 1 on hover and keyboard focus with a two-pixel outline. There were no application errors on the completed walks.

The last full run used the command above with `--logfile=/tmp/cs-zr-onboard/p5topics.log`. All 43 tests passed. The additional handoff check opens a file from the topic list before referral, then checks the same link as client, colleague and administrator. None can use the old link after referral. The original sender still has the earlier answer and filename in their private history.

## Comparison and deviations

The side-by-side review used the approved third stage in Chrome. The product has the guided studio bar without the presentation tabs, try-it banner or teaching cards around the prototype. It adds links back, a language selector and sign-out. Desktop uses a 1,200-pixel work area after narrowing the first build. The rail uses the product's dots and icons. On phones the rail scrolls horizontally with counts visible and the right column follows the main content.

- Collect opens Files. The sample starts on Zalo. Real file names, dates, counts, upload limit, empty state and source names replace the sample data. Messages size to their text, show a real date control, and display the stored screenshot. Page chips and the four toolbar buttons use the product's controls. A new page can be written directly on the blank editor. Pictures are private references. The editor keeps headings, lists, emphasis and pictures, and removes unsupported markup.
- The document uses real plan areas and their order. Numbers can have gaps where an answer is skipped or passed on or a line has been dropped. Dates are localised. A person without a right to open a setting sees no destination link. Some staff links open the destination screen at its starting step. Only the assigned analyst or client can change the form. Handwritten lines include an area, source, action and comment control. Their initial words are kept as the quote. This phase does not infer a source passage from a pasted message.
- A manual requirement needing attention appears as a draft in the document and **Needs you** in the settings review. This protects the administrator from applying an unstructured statement as a setting. Form lines can be skipped from Answers. The drop icon is for written lines. The main contact can confirm or leave comments. Staff can send the document. The menu-free client does not see **See them as settings**.
- The reader remains disabled in this phase. The help card explicitly mentions administrator review. Provider checks, extracting claims, source clashes and re-reading follow in P6. No real email was delivered from the private copy.

## Guided Studio §10

| Items | Result |
|---|---|
| 1–5 | The two specified views share the top bar, rail, main content and summary column. No additional wizard or drawer. |
| 6 | Page saves and source history persist. A message or new requirement must be submitted. |
| 7 | Partial. Collection, document actions, export and confirmation work. Some links open the parent setting. Reading is reserved for P6. |
| 8 | Access and the live lock are enforced on the server. |
| 9–10 | Shared tokens and styles, source counts, empty, populated, failure and narrow states. |
| 11 | English, Vietnamese and Indonesian. Client text remains in its original language. |
| 12 | Chrome and clone results above. The real outgoing mailbox is outside the isolated test. |

## Release

CS26–CS28 record file privacy, confirmation and first save. The final suite passed 43 of 43 with no errors. Both catalogues contain 1,291 distinct entries and no empty translations. The last browser pass showed the attached topic file with its topic chip beside the separately uploaded file. The 31 test images were removed. Queued for the next combined release on all five databases. No live changes made during testing.
