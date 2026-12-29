# Payroll, Add employee and Ask PayAI

All eight changes are in the local worktree. No commit, push, deployment, app start or database access took place. The coordinating session owns the practice-copy and Chrome checks below.

The changed modules are `pb_payruns` 19.0.3.6.5, `pb_payhub` 19.0.1.7.1, `pb_new_hire` 19.0.1.10.10 and `pb_learn` 19.0.20.13.62. The folder for the Payroll hub is `pb_payhub`. Its action is `pb_pay_hub`.

## Checks completed locally

- 10 Pay runs checks passed in `pb_payruns/tests/js/board.test.mjs`. They cover the counter, contributions, currency totals, submission and reviewer wording.
- 12 Add employee checks passed in `pb_new_hire/tests/js/studio_display.test.mjs`. They cover dates, progress, review text, month names and notes.
- 140 checks passed in `pb_learn/tests/js/calm.test.mjs`, including the new checks for the helper's location.
- 20 file-based Python tests passed. I ran the methods that need no records from the Add employee static and catalogue tests and the Payroll hub static and board tests with a standalone test runner. The old menu test missed the existing Insights tab. I updated its expected list and included Insights in the language check. The menu order did not change.
- The product's translation reader found all 317 checked Pay runs phrases and 27 Payroll hub phrases in each language. The checks included the code markers, replacement fields and the named controls in the findings. All six language files passed `msgfmt --check`. The Add employee template matched both catalogues.
- Changed Python and JavaScript parsed, XML parsed, the three stylesheets compiled and `git diff --check` passed. No screenshots or PNG files were created.

## Checks for the coordinating session

Use the same practice records at 1280 × 720, 1440 × 900, 768 × 1024 and 390 × 844. Start at 1280 × 720 for each fault. EN, VI and ID mean English, Vietnamese and Indonesian. The screen instructions below are checks to run, not observations from a browser.

### C1 · An officer could not open Runs

**Cause and change.** `pb_payruns/models/pb_payruns.py:101` followed a pay scheme link while filtering by company. That required permission to read formulas. The board now checks the scheme's company separately, using a restricted lookup for users who cannot read formulas. The run and payslip searches still apply the reader's own permissions. The linked scheme supplies only the company and currency for this calculation at lines 2748 and 2775. The side menu also missed the Officer group at `pb_payhub/data/pb_sidebar.xml:46`. It now matches the roles already accepted by Payroll search. Managers inherit Officer. No formula or payroll record permissions were added.

**Test and screen.** Run `test_officer_board_without_formula_rights` in `pb_payruns/tests/test_run_screen.py:224` and the Payroll menu membership test in `pb_payhub/tests/test_payhub.py`. In EN, open **Payroll → Runs** as an Officer with no formula group. Check the month, counts, filters, an empty run linked to a scheme and a populated run. An empty run linked to another company must stay out. Repeat as Manager. Verify the officer still cannot open or edit formulas. Actual access and company filtering need the practice database.

### C2 · A missing employer charge looked like zero

**Cause and change.** `pb_payruns/models/hr_payslip_run.py:522` uses zero when there are no employer lines. The drawer at `pb_payruns/static/src/js/payruns.js:896` used to label this as the employer's cost. The board now shows **Company contributions** only when there is an employer charge line, including a genuine zero. The batch calculation at `pb_payruns/models/pb_payruns.py:2713` uses the scheme's employer role and the existing absolute-value rule. It skips cancelled payslips and breakdown lines. Full cost still means gross plus these charges. Add employee still estimates a full month for one person.

The board checks currency codes before adding amounts, even when symbols match. A run with conflicting currencies gets a message instead of a single total. Open the full payslip to see each person's amounts. No exchange rate is assumed.

**Test and screen.** The board tests passed for missing, zero and positive charges, two dollar currencies and mixed totals. Run `test_board_contributions_need_a_line_and_one_currency` at `pb_payruns/tests/test_run_screen.py:250` to check the actual line calculation. As Payroll Officer in EN and ID, open **Payroll → Runs → a run → The money**, then **Open the full run**. Try no charge, a zero charge, a negative charge with a breakdown, a second currency and a cancelled second slip. For the example in the findings, three people at ₫19,030,000 each give ₫57,090,000 gross. With no extra charge lines, the contribution tile should be absent. Database totals and the displayed result remain unverified.

### C3 · Submitting restarted the workspace

**Cause and change.** The form notification at `pb_payruns/models/hr_payslip_run.py:1249` asks for a page reload. The board also refreshes itself. At `pb_payruns/static/src/js/payruns.js:994` the board now removes that follow-up only for a successful submission notification. The message stays. Other actions keep their follow-up.

**Test and screen.** The board test saw one board refresh, the success message and no page reload action. As Payroll Officer in EN, use **Payroll → Runs → a ready draft → Submit for approval**. Check the new stage, counts and filters without the opening screen. A real submission and saved approval state need the practice app.

### C4 · Stage labels overlapped

**Cause and change.** The month's labels were kept on one line. The drawer divided a narrow row equally and the full run clipped supporting text. See `pb_payruns/static/src/scss/payruns.scss:88` and `:436`, and `pb_payruns/static/src/scss/payrun_screen.scss:182`. Labels now wrap. The month switches to a vertical list in a narrow panel. The drawer uses a grid and stacks the stages on small phones.

**Test and screen.** Both stylesheets compiled. The drawer's declared stage colours give contrast from 6.20 to 12.73 against their backgrounds. As Payroll Officer in EN, VI and ID, check **Payroll → Runs → a run → Where it is → Open the full run**. Repeat with filters open. Check all five month labels and all three drawer stages, wrapping, focus and the last action at each width. Actual spacing, contrast and overflow need Chrome.

### C5 · Warning owners and counts

**Cause and change.** The warning gave its owner a short, fixed space and cut off the text. The card and drawer now give it a wrapping row at `pb_payruns/static/src/scss/payruns.scss:239` and `:465`. The filter counter at `pb_payruns/static/src/js/payruns.js:177` used a fixed plural. It now follows the total in both “1 pay run” and “1 of 2 pay runs”. VI and ID use their own count wording.

**Test and screen.** The board counter test passed for one and two. The declared owner text on white gives 10.64 contrast. As Payroll Officer in EN, VI and ID, open **Payroll → Runs** with one run, then several, and filter to one match. Open a draft with an attendance warning. Verify the full team name on the card and in its drawer. Real counts, chip width and wrapping need Chrome.

### C6 · Payroll language gaps

**Cause and change.** The hub lacked an Indonesian catalogue and most board entries were missing. Stage explanations at `pb_payhub/models/pb_pay_hub.py:47` were fixed English. The board now translates the supplied approval titles at `pb_payruns/models/pb_payruns.py:2060` and leaves custom titles alone. The card and drawer use “Waiting for %s” at `pb_payruns/static/src/js/payruns.js:673` and `:842` to avoid a conflicting translation of “With %s”. The Payroll menu, actions, tracker, board, warnings and drawer have ID and VI entries.

**Test and screen.** The catalogue checks and `pb_payhub/tests/test_payhub.py:403` passed. Run `test_custom_approval_titles_stay_as_entered` on the practice copy. As Payroll Officer in ID, open **Payroll → Runs → a waiting run**. Look for **Menunggu** followed by the reviewer, then check the money labels, history and buttons. Repeat in VI and look for **Kiểm tra bảng lương**. Verify the actual loaded menu and saved approval titles after switching languages.

### C7 · Add employee

**Cause and change.** Date helpers disagreed at `pb_new_hire/static/src/js/studio_util.js:71`, `pb_new_hire/models/hiring.py:415` and `pb_new_hire/models/studio_welcome.py:579`. Printed dates now use day, local short month and year. The native input stays unchanged. At `pb_new_hire/static/src/js/new_hire_studio.js:1327`, an applied hire completes all seven steps. A pending request keeps its draft progress. The review at `step_check.js:94` explains clocking, lateness and overtime.

The month already contains the Vietnamese word for month. The step 3 heading at `pb_new_hire/static/src/js/step_pay.js:12` and the Vietnamese example sentence now use it once. Two sources used different wording for the same start date. `pb_new_hire/models/payslip_example.py:113` gives both the same sentence. `pb_new_hire/static/src/js/record_panel.js:162` avoids printing the same example notes again while the matching pay calculation is visible.

**Test and screen.** The offline checks passed for 27 Dec 2026, 27 thg 12 2026 and 27 Des 2026, the seven statuses, pending requests and note visibility. Run `test_mid_month_start_matches_the_example_note` and `test_p3b_words` with records. As HR Officer in EN, VI and ID, open **People → Add employee**. Use a mid-month start, enter pay at step 3, skip optional steps and review a worker who does not clock in. Check one first-pay note, one month name, clear rules and a completed count after the employee is added. Confirm a pending request can still be withdrawn. Saved hires and the whole page need the practice app.

### C8 · Ask PayAI covered controls

**Cause and change.** The launcher at `pb_learn/static/src/coach/coach.scss:24` was fixed over the bottom corner. It now uses a place in the top bar, or its own row when the bar is absent. See `coach.js:288`, `coach.xml:44` and `coach.scss:1218` in the same folder. The same button still opens the helper. At narrow widths the icon retains its accessible name and title.

**Test and screen.** The helper test passed for the full-screen starting position and mounting the top bar. The declared fallback button colours give 6.84 contrast at rest and 15.08 on hover. In EN, VI and ID, check **Payroll → Runs → Open the approval → Refuse** as the assigned approver, **People → Add employee → step 3** as HR Officer and **Workforce → Time Off → Overview → Approval queue** as a reviewer. Inspect the bottom action and last line in each panel, with and without the top bar. Open and close Ask PayAI by keyboard and pointer. Do not refuse a real request. Actual button placement, focus, scrolling and drawer transitions need Chrome.
