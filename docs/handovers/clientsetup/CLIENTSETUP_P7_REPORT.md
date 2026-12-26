# P7 · Excel and the remaining areas

## Plan

Reconcile the installed catalogue against all 352 approved entries. Add the remaining 164 with an example and a plain explanation per question in all three languages. Keep the two global and two individual help controls available throughout Plan and Answers. Check the saved shape and destination against the bank. Use existing approved services only. Keep missing settings on the to-do list.

Give a platform administrator **Download** and **Import filled sheet** on the plan. Include only enabled, retained questions, one sheet per area, and support plain answers and notes. Recheck the plan, tenant, assignment, prior answers, format and live state before importing. Show actual totals for answers, matches, questions and extra notes. Never update a setting from a workbook.

Check T1, T7, T13 and T17–T20 including a ten-answer round trip, ambiguous and repeated imports, workbook limits, private referrals, live lock, language and complete help coverage. Run the full module suite on the private clone and compare the plan and answers in Chrome at desktop and phone widths.

## What was built

Client set-up 19.0.6.0.0. The catalogue now has the 352 approved keys at positions 1 to 352. An independent comparison against the bank matched the English question, example and details for every key. All 1,056 texts matched. Both catalogues contain 2,003 unique nonempty entries. Help and translated table columns are checked by model reference, including repeated text. Only enabled topics and installed processes contribute to the client total.

In the platform administrator's **Set-up plan**, use **Excel, out and back → Download**. The first tab gives directions and each enabled area has a separate tab with Question, Answer, Notes, How to answer, Example and Details. Blank answer and notes cells use a different fill. Short choices have a drop-down. Each list item is a new line with a vertical bar separating the parts. No answers, file names or referrals are exported. **Import filled sheet** recognises the downloaded language, checks the company and current plan, and uses each question's normal answer parser. The four totals show what was read, matched, unclear or added to Requirements. Expand **Questions to check** to see the affected questions.

The workbook carries a signed identifier for the plan, independent of the language. It carries no signing secret. Reject non-workbooks, oversize files, invalid headings, formulas, macros, a different company and changed or removed answered questions. An exact repeated import creates no duplicate answers or remarks. Unclear rows and conflicting answers become questions. A passed or skipped answer blocks the affected upload. The existing answer is kept. These controls apply on the server. An administrator can download an existing live plan for reference but cannot import it.

## Reviewed destinations

| Area | What the administrator can apply after accepting a draft |
|---|---|
| People | PE-04 adds named cost centres with distinct codes through the organisation screen. A team name is a note. It does not move staff. |
| Payroll | PY-12 changes the percentage used to flag changes in take-home pay, including off. |
| Claims | EX-03 and EX-07 use the existing claim limit and payment route controls independently. |
| Hiring | HI-01 uses the country's existing recruiter, lead and stand-in operations. Dates need a named stand-in. An inactive country requires checking in Hiring. |
| Reviews | TA-05 sets Goals, Skills and Questions shares on a single editable goal year's review form. The shares must sum to 100. It does not publish the form. |
| Learning | LE-11, LE-12 and LE-13 set the morning assignment limit, learner and manager feedback and scheduled report choices. |
| No setting | PE-01 and EX-04 are to-dos, with guidance for handling missing departments and receipt amounts. |

## Tests

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-p7-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p7all2.log'
```

The same private command was used for the focused runs below, changing the test selector and log name.

| Run | Selector | Result |
|---|---|---|
| p7sheet1 | /pb_client_setup:TestSheets | 3 passed. A fourth test found an old clone sample with the same wording as the pay-day question. A question-only lookup would pick the wrong row. |
| p7sheet2, p7bank | /pb_client_setup:TestSheets | 4 passed after matching area, question, guidance and both help texts. The first bank run still used the earlier manifest. |
| p7bank2 | /pb_client_setup:TestSheets,/pb_client_setup:TestSetupAnswers | All 15 passed with all 352 questions loaded. |
| p7review | /pb_client_setup:TestReview.test_more_reviewed_settings,/pb_client_setup:TestReview.test_t7_no_setting_for_departments_or_receipts | Both passed. All relevant optional modules installed on the clone. |
| p7all1 | /pb_client_setup | Test service was killed during asset generation while a separate release was active. No result. The next run was held until that release ended. |
| p7all2, p7all3 | /pb_client_setup | Both runs passed all 62 with zero errors or failures. The second used p7all3.log after the file error, label contrast and text editing fixes. |

T1 removes a question from the plan and workbook. T7 checks unsupported targets. T13 imports ten matches, one unclear answer and one note twice, two shifts and an amount-based route. T17 and T19 check all 352 identities and help texts, all three workbook languages and cross-language import. T18 and T20 check a live plan, wrong company, private referral and changed answer. The adapter test checks draft status before acceptance, source history only after Update, then reads actual saved values. No pre-existing application assertion failure observed.

## Deviations

Some approved entries describe several linked choices or a number along with a choice. Where a yes/no answer alone would lose the detail, the existing row editor captures the parts together. A file with associated fields uses the attachment and accompanying text or rows. The sample sheet in the prototype is a message only. The implementation downloads a real workbook and lists unclear questions. A workbook edited by software that removes the document identifier must be copied into a new download. Opening the file and resaving in a third-party spreadsheet application has not been tested.

The catalogue covers all 352 questions. Nine more targets have a reviewed save in this phase. Other new questions remain with a person in **Needs you** unless explicitly marked as a missing setting. They include published templates, wider access, payroll formulas, connections and changes that need a choice of an existing record. Some links lead to the parent screen. They must not be counted as automated settings. A spoken choice that does not match one of the listed answers stays for a person to check. The isolated database contains additional test-only questions from earlier exercises. Its browser plan omits those unrelated rows.

## Background Chrome

Daisy Hill Training on the private clone, 1440 × 900 and 390 × 900. The platform administrator enabled all topics. The plan showed 352 questions including 65 approval routes. Switched the two help controls through all four combinations and overrode a question. Download returned a readable workbook with 12 area sheets and a guide. A bad file first showed the general attachments message. Fixed it and verified the message asks for this plan’s Excel file with the headings intact and plain text. Imported the filled workbook twice across two sessions. Both showed 11 answers, 10 matched, one unclear and one extra remark. Expanded Questions to check and opened Into the system.

Small labels measured 4.02 to 1 before darkening them. The final plan sample had a minimum of 4.76 to 1. Hover used a lavender background and dark text. Tab and Shift+Tab between Download and Import filled sheet showed a two-pixel purple outline. No page overflow at either width. The staff shell reported its existing manifest icon size warning.

On the review page the administrator accepted only the Workshop cost centre. Checked the update list contained only Workshop, clicked Update, reloaded and verified Setting updated. The client visited eight areas with examples and details on, then hid and restored one explanation. No client console errors. At 390 px the topic strip scrolls sideways and cuts off the next topic until scrolled. Long text in narrow answer inputs scrolls within the input. The questions and both help blocks wrap within the page.

## Side-by-side comparison

Compared the two pages side by side with the approved HTML in Chrome. Plan has the staff header, icon rail, assistant button, a test-only warning, administrator and preview switch, live totals and links to the later steps. The prototype has its demo navigation and sample totals. Actual examples expanded in the comparison make the rows taller. The workbook card has the same position and action order with real totals, a file name and expandable questions. On phones the card follows the main list. Answers retains the three columns on desktop. The real client header has language, sign out, saved state and Requirements. The comparison used a cost centre table with actual answers against the prototype's own words example. Topic names, counts, selected item, detail text, inputs, navigation and summary differ with the question and plan. There is no demo footer. The phone stacks these columns.

## Guided Studio section 10

| Items | Assessment |
|---|---|
| 1–5 | Shared header, plan, question, help controls and summary. |
| 6 | Saved answers survive reimport. Settings need explicit review. |
| 7 | Partial. See reviewed destinations and deviations above. |
| 8 | Company, assignment and launch checked at import. |
| 9–10 | Shared parts, responsive layout, progress and file errors checked. |
| 11 | Three languages checked in workbooks and question data. |
| 12 | Private suite and desktop and phone walks passed. |

## Release

Module `pb_client_setup` 19.0.6.0.0. Ledger CS31 and CS32.

Ready for the next combined release. Live version and content checks remain outstanding.
