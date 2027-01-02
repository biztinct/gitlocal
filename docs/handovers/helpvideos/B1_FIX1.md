# Batch 1 fix round 1 (end-of-batch check + independent code review, 30 Dec) — done in worktree hv-batch2

Same rules as the briefs (no commit/push/deploy; "Odoo" never in user-visible text; cosmetic faults are listed,
not fixed). hv-batch2 contains batch 1 and your batch 2 scripts (now committed). Keep batch 2 cases working.

## A. Product (pay-sensitive — minimal, each with a test, version bumps)

A1. **The journal fix is not enough (MUST FIX).** `om_hr_payroll_account` is installed on all six production
    databases. A payroll user with no accounting role can now load a file, but at commit
    `pb_hr_payroll_formula/models/payroll_import_batch.py` (~line 1717) creates the pay run without
    `journal_id`; the default in `om_hr_payroll_account/models/hr_payroll_account.py` (~223) searches journals
    as the user → AccessError. The outer `except` sets the batch to `error` and raises; `pb_import_wizard`
    `do_process` (~229–239) swallows it and returns normally, so the transaction COMMITS: payslips exist with
    no run and the batch is stuck in error. Fix: (1) pass the batch's journal into the run values (and anywhere
    else in validate/process that reads account.journal / account.move as the user — audit the whole four-step
    flow, including payslip creation defaults) using the same narrow rule as the create lookup (id only, the
    batch's own company, user must be allowed to process the batch); never give the user journal read access.
    (2) A failed commit must not leave payslips behind: the failure must roll back what that commit created
    (savepoint around the processing, or re-raise so the request rolls back and the wizard shows the error) —
    choose the smallest safe change and explain it; do not change successful behaviour. (3) Test: a payroll
    user with no accounting group walks create → load → validate → process to a pay run with payslips, with
    `om_hr_payroll_account` behaviour present (if that module is not in this repo/test env, simulate its
    journal default so the test would fail without the fix); and a forced failure leaves no payslips.
A2. **Dead end after a failed commit** in the import wizard (`pb_import_wizard/static/src/js/import_wizard.js`
    ~213): the person stays on step 3 with the commit button; pressing again always says "Please validate
    data first" and step 3 has no way to the batch. Give a clear plain-words message and a way out (go back to
    Validate, which must work again for an errored batch, or "Start again") — en + vi.
A3. **Learn generated files were hand-edited.** `pb_learn/static/content/learn_content.json` and
    `static/src/anchors.json` changed but their source `docs/tutorial_poc/author/data.js` (~9995–10002: "Against
    the previous run", "The vs previous run chip…", "vs previous run, to show the moves.") did not, so the next
    regeneration reverts the Results lesson. Make the edit in the source and regenerate with
    `python3 docs/tutorial_poc/author/tools/gen_learn_data.py` (and whatever produces anchors.json); the diff of
    the generated files must then contain only the intended change. Check batch 2 for the same mistake.
A4. Awards: owner decision 30 Dec — the "Pay it in" default of the 1st of NEXT month (your UTC correction in
    `incentives_board.js`) is approved; keep it, add a line in the report. Change the misleading message for a
    run outside the selected companies from "That pay run no longer exists." to plain words saying it belongs
    to a company that is not selected. A run must not disappear only because it holds a slip with NO company
    (`not in` matches NULL): treat an empty company as allowed.
A5. Help → Help videos: the ten batch-1 videos sit under a heading with no words (group "Back office" has no
    name on that page) while "Payroll" holds only two. Group every office video under the area heading its
    screen belongs to (Payroll, People, Workforce …), for batch 2 too; no blank heading can ever render (test).
A6. Payroll → Results at ≥1280 px: the first-visit tip "Point to ⓘ or a dotted label for help" covers "Show me
    how" until "Got it" is pressed. Place the button (or the tip) so they do not overlap.
A7. Add employee top bar: with the button 95.75 px at 390/360/320; with the button's node removed 95.75 /
    130.25 / 161.75. Not taller, so accepted — no change needed; just confirm nothing regressed.

## B. Matching

B1. Vietnamese "Làm sao…" forms that find no video: "Làm sao tải tệp dữ liệu lương tháng này lên?" (load pay
    data), "Làm sao kiểm tra phiếu lương?" (check a payslip), "Làm sao kiểm tra lương cuối cùng của người nghỉ
    việc?" (final pay). Add terms + corpus lines; re-test every batch 1 and batch 2 video with at least two
    natural Vietnamese and two Indonesian questions each (Indonesian found only 2 of 10 for batch 1, and "send
    for approval" went to "Run this month's pay").

## C. Videos to re-record (fix the practice data, not the screen)

C1. `office.compare-with-last-month`, 42 s to the end, both languages: Minh's insurance lines show drops exactly
    double the deduction (Social ▼₫2,880,000, Health ▼₫540,000, Unemployment ▼₫360,000) in amber: last month's
    practice payslip is wrong. Seed a correct previous month so the comparison shows a believable small change
    (for example overtime this month), and say in a caption what changed.
C2. `office.give-a-loan`, last 5 s, both languages: amber banner "A pay scheme has people with loans but no pay
    item for loan repayments. Nothing is taken from their pay until one is chosen." contradicts the caption.
    Seed the practice pay scheme with the loan repayment item the product expects (through the product's own
    setting, before the scheme goes live in the seed order), so the banner is not shown and the caption is true.
    Also the loan dialog is cut off in the picture (buttons at the bottom 10–46 s, title at the top 50–58 s):
    scroll/position so the part being talked about is fully visible.
C3. `office.download-the-bank-file`, Vietnamese screen only: filmed with the old heading "Hết tiền"; just needs
    re-recording now that the product says "Tiền chi ra". Also end the video a few seconds after Download with
    something on screen that proves the file was made (the downloaded-file state on the page), and split the
    90–105 character caption.
C4. `office.pay-a-bonus`: the practice scheme has no bonus item, so the dialog warns the award "would not appear
    on anybody's payslip" and names the raw code INCENTV. Seed the bonus item the same way as C2 so the video
    shows the normal case; re-record. (Raw code in the warning: list only.)

## D. List only (add to the leftovers list in the report; do not fix)

Everything in the checker's "cosmetic" list: "Commit"/"Formula configuration" wording, raw dates
"2026-12-01 → 2026-12-31", "₫-1,440,000", "Choose a payrun", "Kết quả mở", "₫50,155,500 VND",
`{account_last4}{birth_year}`, "Ready To Check", "1 settlements", "Retro/Proration/Delta/Trace", "Nothing matches
“” here", "1 of 0 awards", English leftovers on Vietnamese screens, cut-off Settle label in the Vietnamese side
menu, "January 2027" in the Vietnamese month picker, +2–3 px bar height at ≥1280 px with the full button.

Tell me exactly: which seed variants to re-run (b1 main/bank, b2), which cases to re-record, which modules
changed. Run all offline tests. Append "Fix round 1" to B1_PAY_VIDEOS_REPORT.md.
