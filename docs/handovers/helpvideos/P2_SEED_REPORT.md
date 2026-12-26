## P2 seed report

Extended the practice seed and README for all 21 cases. No case, kit or product files changed.

- **Start** keeps the login reset, 39 days left and five shifts to confirm. Alerts are enabled. The summary reports the website’s app name.
- **Answers** adds Hoa’s public reply and a generated, searchable handbook PDF. Approved annual leave remains the only finished request.
- **Leave** keeps 9 annual and 30 sick days available. Half-day sick leave is enabled. One full Thursday awaits Minh for document upload, status and withdrawal. The annual request and Tuesday afternoon stay clear. Mai’s Monday and Tuesday absence precedes Wednesday’s holiday.
- **Pay** translates all eight lines on all three slips into Vietnamese and Indonesian. Checks cover basic pay, deductions, net and tax.
- **Time** leaves today’s clock empty, keeps last week’s totals and next week’s shifts, and adds an overtime route with no requests. Tuesday–Friday omit today’s shift. Monday keeps it for Home’s one gap and uses Friday for the fix. Start Monday at 07:00 Vietnam time or later because the time hub uses UTC.

**Case changes needed**

- `answers.ask-hr.js:22,48` and `answers.read-policies.js:23,36` must open More first. Phone Home hides these tiles. Use `[data-pbme-group] a` because the wrapper carries the attribute.
- `answers.see-your-requests.js:28` must select `a.is-ok` because two leave rows match.
- `start.put-on-your-phone.js:45` should compare the guide with the app title metadata. The website can belong to another demo company.
- `pay.open-your-payslip.js:87` and `pay.see-your-tax.js:46` need localized labels.

Compilation, 3,653 simulated dates, PDF rendering and product text extraction passed. The handbook, HR thread and holiday fields cannot store translations. The orchestrator must enable `pb_me_payai` and verify two `hv_demo` runs and browser behavior. I did not run the seed, install packages, commit, push or deploy.
