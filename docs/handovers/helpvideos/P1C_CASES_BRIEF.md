# P1C brief: two more sample cases

You are a worker for the HELPVIDEOS programme. Read `docs/handovers/helpvideos/HELPVIDEOS_PROGRAM.md` (rules R1-R11),
`HELPVIDEOS_FACTS.md` (F-PEOPLE, F-PAY, F-TIME, F-LANG) and `HELPVIDEOS_LEDGER.md`, then `tools/help-video/README.md`,
`kit.js` and the working example `tools/help-video/cases/leave.ask-for-days-off.js` (it records and passes on English
and Vietnamese screens). Do this brief; do not start other agents, commit, push, deploy or install packages.

## Goal

Write two cases in the same style as the example. The orchestrator runs them; you cannot reach the app.

### `cases/pay.open-your-payslip.js` (group "Pay", set 1, role employee, pages `/my/payslips`)
Title en "Open and download your payslip". Steps and English captions (use as written):
1. Tap Payslips at the bottom of the screen.
2. On a phone your pay is hidden. Tap Show amounts to see it.
3. Tap a month to open that payslip.
4. Here you see what you earned, what was taken off, and your net pay.
5. Tap Payslip PDF to download a copy.
Checks: the list shows three payslips; after Show amounts the newest row shows the Net of F-PEOPLE; the detail page
shows Basic salary 18,000,000 and the Net; the PDF link answers 200 with a PDF content type (fetch it with the page's
own session, `page.request.get`; do not open a viewer in the recording).

### `cases/time.fix-a-clock-time.js` (group "Time", set 1, role employee, pages `/my/work/timesheet`)
Title en "Ask to fix a wrong or missing clock time". Steps and English captions (use as written; in step 6 use the
label of the button the seeded person really gets, see `pb_ess_workforce/views/portal_templates.xml:357-358`):
1. On Home, look under Needs you. Tap the line about your timesheet.
2. This is your timesheet. One day has no clock time.
3. Go to Request a fix and choose that day.
4. Type the time you started and the time you finished.
5. Say what happened in a few words.
6. Tap Send to my manager.
7. Done. Your manager checks it. The day is fixed when it is approved.
The missing day is the last working day before today (F-PEOPLE); if that day is in last week, the case must move to
the previous week with the page's own "Previous week" control (and say so in an extra caption). Times 08:00 and 17:00,
reason "I forgot to clock in." Checks: the missing day is flagged before; after sending, the page shows its success
message and the day shows a waiting fix (read the template to see how); no server error.

## Rules for both
- Selectors from the templates (`pb_me_portal/views/portal_templates.xml`, `pb_ess_workforce/views/portal_templates.xml`,
  their `static/src/interactions/*.js`); prefer `name=`, `data-*`, `href` over visible text; no text that exists in one language only.
- Vietnamese captions: natural, short, and using the product's own labels from the modules' `i18n/vi_VN.po` for every
  button or page name. Indonesian captions are shown over English screens, so button names stay in English.
  Give title and ask phrases in en, vi, id like the example. Never the word "Odoo".
- Each video under 60 seconds. No waits longer than needed.
- Files in scope: the two new case files and, only if truly needed, small additions to `cases/common.js`. Do not change
  `kit.js`, `run.js`, the seed, or product modules. If the kit lacks something, say so in the report instead.

## Checks to run (report each)
1. `node --check` on both files. 2. `node tools/help-video/catalog.js` lists three cases.
3. For every selector: the template file and line it comes from. 4. For every Vietnamese button or page name: the `.po` file and msgid.

## Report (at most 300 words, to the report file)
Files, checks 1-4, anything you could not confirm by reading, and any product defect you noticed.
