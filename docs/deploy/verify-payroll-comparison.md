# Check a payroll comparison through Payobook

Use a payroll administrator for the draft, an HR administrator for employee changes and the assigned approver for each request. Keep workbooks, employee details and test accounts out of Git. This procedure uses existing screens. Customer settings stay in their own database.

## Set up a comparison

1. In **Payroll configurations**, choose **Clone** on the starting scheme. Open the copy, use **Settings** to change its name, code and effective date, then **Save & close**. Check the company, currency, clock start date and draft status. Leave the prior scheme alone.
2. In **Build**, add the ongoing rates as contract inputs. Check whether amounts already paid are included in gross pay. A rate used for comparison must not add the same earnings again.
3. In **Records Desk**, select the new scheme and just the rate fields. Use **File** and **Export with data**. Keep leading zeros. Match each number and name, hold repeated or conflicting rows and check that a contract exists. Import the edited file, review the counts and submit the matched changes. The assigned reviewer uses **Approvals** and **Approve**. Export again after approval and compare every value.
4. Under **Validate**, choose **Export Template**. Use source row references in place of personal identifiers. Check the currency unit and leave unavailable inputs blank. Use **Import Excel** once per batch. Each upload adds samples. If interrupted, check the last saved sample before continuing.
5. Compare gross and net for every row against the original workbook. A preview has no independent expected result. Do not use **Snapshot as expected** to establish that a workbook matches. Keep the scheme in draft while any policy or payment question is open.

## Check leave and payment settings

- Use **Leave set-up** to review each kind of leave. Use **Save** to keep a new kind off. Check the pay source, units and who can enter it. Keep projected entitlement separate from days available on the request date.
- On the isolated copy, use an HR-only hourly kind with **Given by HR** to test fractional balances. Confirm hours per day first. In **People → Updates → Leave opening balances**, set **Balances as at**, choose the kind, upload and use **Show me the changes**. Check the date, total and names before sending for approval. Download the same date and type after approval. Compare every balance. Never credit a projection alongside automatic accrual.
- In **Approval Matrix**, open **Leave** and choose **People**. Choose the supervisor and the named reviewers. Check **Try an example** with an employee who reports to that supervisor. Check missing approvers too. Reopen the draft and confirm the step order. Leave it unpublished until all seats and backup rules are confirmed.
- In the bank export layout, check field order and the currency. Use **Stop offering it** to keep an incomplete format out of payment runs. Confirm the full workbook structure and recipient details separately before any bank use.

A comparison does not issue a payslip or payment. Check eligibility, overtime approvals, any outstanding adjustments and the payment split separately before using a scheme for a pay run.
